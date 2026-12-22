# -*- coding: utf-8 -*-
"""
智审云筑 - LLM 模块（三 Provider 可插拔）
==========================================
BaseLLM 抽象 → MockLLM / DeepSeekLLM / OllamaLLM
- MockLLM：零成本跑通全链路，返回结构化规则结果（无网络依赖）
- DeepSeekLLM：OpenAI 兼容 SDK 调用 deepseek-chat
- OllamaLLM：本地 Ollama HTTP 调用（数据不出内网，专利工法保密场景）

环境变量切换：ZY_LLM_PROVIDER = mock | deepseek | ollama
"""
import json
import re
from abc import ABC, abstractmethod

from app import config


class BaseLLM(ABC):
    """LLM 统一接口：审查结论生成 + 重排序 + 答疑。"""

    name = "base"

    @abstractmethod
    def chat(self, messages, temperature=None, max_tokens=2048) -> str:
        """messages: [{"role":"system"|"user", "content": str}] -> 文本"""

    def review_issue(self, clause_text, doc_excerpt) -> dict:
        """单条文对文档片段的审查：返回 {ok, level, issue_desc, revision, confidence, clause_ref}"""
        prompt = self._build_review_prompt(clause_text, doc_excerpt)
        out = self.chat([{"role": "user", "content": prompt}], temperature=config.LLM_TEMPERATURE)
        return self._parse_json(out, default={"ok": True, "level": "一般", "issue_desc": "", "revision": "", "confidence": 0.5})

    def rerank(self, query, candidates, top_n=None) -> list:
        """LLM 重排序：对候选条文按与 query 的相关性重排，返回排序后的候选列表。"""
        if not candidates:
            return []
        top_n = top_n or config.GKGR_RERANK_N
        try:
            brief = "\n".join(
                f"[{i}] {c['doc_id']} {c.get('clause_no','')}: {c['chunk_text'][:80]}" for i, c in enumerate(candidates))
            prompt = (
                f"你是建筑规范检索重排器。查询：{query}\n"
                f"候选条文：\n{brief}\n"
                "请仅输出按相关性降序排列的候选编号列表，JSON 格式：[0,2,1]，不要输出其他内容。"
            )
            out = self.chat([{"role": "user", "content": prompt}], temperature=0.0, max_tokens=200)
            order = re.findall(r"\d+", out)
            ranked = [candidates[int(i)] for i in order if int(i) < len(candidates)]
            return ranked[:top_n] or candidates[:top_n]
        except Exception:
            return candidates[:top_n]

    def answer_question(self, question, evidence_text) -> str:
        """RAG 答疑：基于检索条文生成带溯源的回答（溯源标签由上层拼接）。"""
        prompt = (
            f"你是建筑规范专家。请严格基于以下规范条文回答工程师的问题，"
            f"不得编造条文中没有的内容。若条文不足以回答，明确说明。\n\n"
            f"规范条文：\n{evidence_text}\n\n问题：{question}"
        )
        return self.chat([{"role": "user", "content": prompt}], temperature=config.LLM_TEMPERATURE)

    def _build_review_prompt(self, clause_text, doc_excerpt) -> str:
        return (
            "你是建筑施工规范审查专家。请判断待审文档片段是否违反以下规范条文。\n\n"
            f"规范条文：{clause_text}\n\n待审文档片段：{doc_excerpt}\n\n"
            "请输出 JSON：{\"ok\": true/false, \"level\": \"严重|一般|建议\", "
            "\"issue_desc\": \"问题描述（若无问题为空）\", \"revision\": \"整改建议（若无问题为空）\", "
            "\"confidence\": 0-1之间的置信度}。只输出 JSON。"
        )

    def _parse_json(self, text, default=None):
        default = default or {}
        try:
            # 提取首个 JSON 对象（容忍前后杂文）
            m = re.search(r"\{.*\}", text, re.S)
            if not m:
                return default
            return json.loads(m.group(0))
        except Exception:
            return default


class MockLLM(BaseLLM):
    """规则化 Mock：关键词规则引擎，无网络依赖，保证全链路可演示。"""

    name = "mock"

    # 常见违规模式规则库（演示用途，可扩展）
    RULES = [
        {
            "keywords": ["未设置", "未安装", "无", "缺少", "没有"],
            "level": "严重",
            "revision": "补充设置并验收",
            "confidence": 0.72,
        },
        {
            "keywords": ["不符合", "低于", "小于", "不足"],
            "level": "严重",
            "revision": "按规范要求整改至合规参数",
            "confidence": 0.78,
        },
        {
            "keywords": ["未见", "未提供", "缺", "遗漏"],
            "level": "一般",
            "revision": "补充相应资料/记录",
            "confidence": 0.65,
        },
        {
            "keywords": ["应", "必须", "严禁"],
            "level": "建议",
            "revision": "核对是否执行强制条文，补充影像与验收记录",
            "confidence": 0.55,
        },
    ]

    def chat(self, messages, temperature=None, max_tokens=2048) -> str:
        # 提取最后一条用户消息
        content = messages[-1]["content"] if messages else ""
        if "重排" in content or "相关性降序" in content:
            # 重排序请求：原序返回
            nums = re.findall(r"\[(\d+)\]", content)
            return json.dumps(list(range(len(nums))), ensure_ascii=False)
        if "规范条文：" in content and "问题：" in content:
            # 答疑请求：基于条文做摘抄式回答
            clause = self._extract_section(content, "规范条文：", "问题：")
            question = content.split("问题：")[-1].strip()
            head = clause.strip().split("\n")[0][:60]
            return f"根据《{head}》，针对“{question}”，条文明确要求：{clause.strip()[:120]}。建议核对现场实际执行情况并留存记录。"
        # 审查请求
        clause = self._extract_section(content, "规范条文：", "待审文档片段：")
        doc = content.split("待审文档片段：")[-1].strip() if "待审文档片段：" in content else ""
        return json.dumps(self._rule_check(doc, clause), ensure_ascii=False)

    def _extract_section(self, text, start, end):
        if start in text and end in text:
            return text.split(start, 1)[1].split(end, 1)[0]
        return text

    def _rule_check(self, doc, clause):
        for rule in self.RULES:
            if any(k in doc for k in rule["keywords"]):
                return {
                    "ok": True,
                    "level": rule["level"],
                    "issue_desc": f"文档片段出现“{'/'.join(rule['keywords'])}”类表述，与条文要求存在偏差风险：{doc[:50]}",
                    "revision": rule["revision"],
                    "confidence": rule["confidence"],
                }
        return {"ok": False, "level": "一般", "issue_desc": "", "revision": "", "confidence": 0.3}


class DeepSeekLLM(BaseLLM):
    """DeepSeek 官方 API（OpenAI SDK 兼容）。"""

    name = "deepseek"

    def __init__(self):
        from openai import OpenAI
        if not config.DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY 未配置，无法初始化 DeepSeekLLM")
        self.client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)

    def chat(self, messages, temperature=None, max_tokens=2048) -> str:
        resp = self.client.chat.completions.create(
            model=config.DEEPSEEK_MODEL,
            messages=messages,
            temperature=config.LLM_TEMPERATURE if temperature is None else temperature,
            max_tokens=max_tokens,
            timeout=config.LLM_TIMEOUT,
        )
        return resp.choices[0].message.content or ""


class OllamaLLM(BaseLLM):
    """本地 Ollama（HTTP 调用，数据不出内网）。"""

    name = "ollama"

    def __init__(self):
        import requests
        self.http = requests

    def chat(self, messages, temperature=None, max_tokens=2048) -> str:
        resp = self.http.post(
            f"{config.OLLAMA_BASE_URL}/api/chat",
            json={
                "model": config.OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
                    "num_predict": max_tokens,
                },
            },
            timeout=config.LLM_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "")


class LLMFactory:
    """Provider 工厂：mock | deepseek | ollama。"""

    @staticmethod
    def create(name=None):
        name = (name or config.LLM_PROVIDER).lower()
        if name == "deepseek":
            return DeepSeekLLM()
        if name == "ollama":
            return OllamaLLM()
        return MockLLM()
