# -*- coding: utf-8 -*-
"""
智审云筑 - 偏差检测器（ErrorAnalyzer）
=======================================
对"文档片段 × 检索条文"对执行一致性判断：
- 关键词/数值强特征比对（文档违反条文要求的特征词命中）
- 缺失性特征（应做而未做的表述：未/无/缺少/未见）
- 返回 {violated, level, desc, confidence}
"""
import re

# 违反特征词库（按严重度分级）
VIOLATION_STRONG = {
    "未设置", "未安装", "未做", "未进行", "未按规定", "未经验收", "未检测",
    "未加设", "未采取", "未落实", "无", "缺少", "没有", "未提供", "未见证",
    "不符合", "低于", "小于", "不足", "达不到", "未满足", "超限", "违规",
}
VIOLATION_MEDIUM = {
    "未见", "未", "缺失", "缺", "遗漏", "未记录", "未附", "未见资料",
}
MANDATORY_WORDS = {"应", "必须", "严禁", "不得", "不应"}

# 数值对比模式：规范要求 ≥X / ≤X，文档出现相反数值
NUM_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(mm|m|MPa|d|天|层|%|℃|小时)?")


class ErrorAnalyzer:
    def analyze(self, doc_excerpt, clause_text, llm=None) -> dict:
        """规则先行 + LLM 兜底。返回 {ok, level, desc, confidence}"""
        if not doc_excerpt or not clause_text:
            return {"ok": False, "desc": "", "level": "一般", "confidence": 0.0}

        # ---- 1) 缺失性特征（强信号） ----
        for w in VIOLATION_STRONG:
            if w in doc_excerpt:
                return {
                    "ok": True,
                    "level": "严重" if w in {"不符合", "低于", "小于", "未设置", "未安装"} else "一般",
                    "desc": f"文档片段含“{w}”表述，疑似未满足条文要求：{self._snippet(doc_excerpt)}",
                    "confidence": 0.72,
                }
        for w in VIOLATION_MEDIUM:
            if w in doc_excerpt:
                return {
                    "ok": True,
                    "level": "一般",
                    "desc": f"文档片段含“{w}”表述，疑似资料/措施缺失：{self._snippet(doc_excerpt)}",
                    "confidence": 0.58,
                }

        # ---- 2) 数值反向比对（如规范要求≥30MPa，文档写25MPa） ----
        num_conf = self._numeric_check(doc_excerpt, clause_text)
        if num_conf:
            return num_conf

        # ---- 3) LLM 兜底 ----
        if llm is not None:
            try:
                r = llm.review_issue(clause_text, doc_excerpt)
                return {
                    "ok": bool(r.get("ok")),
                    "level": r.get("level", "一般"),
                    "desc": r.get("issue_desc", ""),
                    "revision": r.get("revision", ""),
                    "confidence": float(r.get("confidence", 0.5)),
                }
            except Exception:
                pass
        return {"ok": False, "desc": "", "level": "一般", "confidence": 0.3}

    def _numeric_check(self, doc, clause):
        """提取规范中的数值要求，与文档数值反向比对。"""
        reqs = NUM_PATTERN.findall(clause)
        docs = NUM_PATTERN.findall(doc)
        if not reqs or not docs:
            return None
        for rv, ru in reqs:
            rval = float(rv)
            for dv, du in docs:
                dval = float(dv)
                if ru == du and dval < rval * 0.95 and dval > 0:
                    return {
                        "ok": True,
                        "level": "严重",
                        "desc": f"规范要求 {rv}{ru}，文档出现 {dv}{du}，低于条文要求",
                        "confidence": 0.80,
                    }
        return None

    def _snippet(self, text, n=60):
        s = text.strip()
        return s[:n] + ("…" if len(s) > n else "")
