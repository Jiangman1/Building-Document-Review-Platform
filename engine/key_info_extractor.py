# -*- coding: utf-8 -*-
"""
智审云筑 - 三级关键信息提取器（KeyInfoExtractor）
==================================================
CDDRS 方法：从条文/查询中提取 title（标题/主题）、body（正文）、keyword（关键词）三级信息，
权重 0.5 / 0.3 / 0.2，用于 GKGR 多路加权检索。
"""
import re
import jieba


class KeyInfoExtractor:
    """三级关键信息提取：title / body / keyword。"""

    # 建筑领域高频词表（补充 jieba 分词，提升召回）
    TECH_TERMS = {
        "混凝土", "钢筋", "焊缝", "脚手架", "模板", "砌体", "防水", "保温", "防火",
        "抗震", "荷载", "沉降", "基坑", "支护", "塔吊", "临边", "洞口", "高处作业",
        "消防", "疏散", "喷淋", "烟感", "应急照明", "接地", "绝缘", "电缆", "配电箱",
        "砂浆", "抗压强度", "验收", "隐蔽", "见证取样", "坍落度", "养护", "冬期施工",
        "钢结构", "高强螺栓", "防腐", "涂装", "无损检测", "超声波", "射线",
    }

    def __init__(self, weights=None):
        self.weights = weights or {"title": 0.5, "body": 0.3, "keyword": 0.2}

    def extract(self, text: str) -> dict:
        """返回 {title, body, keyword: [kw,...]}"""
        text = (text or "").strip()
        title = self._extract_title(text)
        body = self._extract_body(text)
        keywords = self._extract_keywords(text)
        return {"title": title, "body": body, "keyword": keywords}

    # ---------- 标题提取 ----------
    def _extract_title(self, text):
        # 取首行/首个冒号前/前 20 字
        first_line = text.split("\n")[0]
        if "：" in first_line:
            return first_line.split("：")[0][:30]
        if "。" in first_line:
            return first_line.split("。")[0][:30]
        return first_line[:30]

    # ---------- 正文提取 ----------
    def _extract_body(self, text):
        # 去首行后取中段（条文的实质内容）
        rest = "\n".join(text.split("\n")[1:]) if "\n" in text else text
        if len(rest) > 200:
            return rest[:200]
        return rest or text[:200]

    # ---------- 关键词提取 ----------
    def _extract_keywords(self, text):
        words = set()
        for term in self.TECH_TERMS:
            if term in text:
                words.add(term)
        # jieba 补充（名词/动词性高频词）
        try:
            import jieba.analyse
            top = jieba.analyse.extract_tags(text, topK=5)
            words.update(top)
        except Exception:
            pass
        # 数字+单位模式（如 5.2.3、28d、C30）作为强特征
        for m in re.findall(r"[A-Za-z]{0,2}\d+(?:\.\d+)*(?:d|MPa|mm|%|层|米|小时)?", text):
            if len(m) >= 2:
                words.add(m)
        return list(words)[:10]
