# -*- coding: utf-8 -*-
"""
智审云筑 - 动态语义知识分块器（继承 CDDRS，参数全面可配置）
=============================================================
算法流程（架构指南 3.2 节）：
1. 正则 [。！？；\\n]+ 切分句子，过滤长度 ≤5 的碎片；
2. 句子编码后计算相邻语义差异度 gamma = 1 - cosine_similarity(sent_i, sent_{i+1})；
3. 动态阈值自适应：alpha = max(0.1, (句子数 - 基准块数) / 句子数)，
   threshold = np.quantile(gamma_values, alpha) —— 文档越长阈值越严，块数自动收敛；
4. 超过阈值的相邻差异点即语义边界，形成初始分块；
5. 长度约束：超长块二次切分（max_chunk_length=512），过短块过滤合并（min_chunk_length=50）。
"""
import re

import numpy as np

from app import config


class DynamicSemanticChunker:
    def __init__(self, emb_model, max_chunk_length=None, min_chunk_length=None, base_chunk_num=None):
        self.emb = emb_model
        self.max_len = max_chunk_length or config.CHUNK_MAX_LENGTH
        self.min_len = min_chunk_length or config.CHUNK_MIN_LENGTH
        self.base_num = base_chunk_num or config.CHUNK_BASE_NUM

    # ---------- 对外主入口 ----------
    def split_text(self, text: str) -> list:
        if not text or not text.strip():
            return []
        sentences = self._split_into_sentences(text)
        if not sentences:
            return []
        if len(sentences) == 1:
            return [sentences[0]]
        gamma = self._compute_semantic_discrepancy(sentences)
        alpha = max(0.1, (len(sentences) - self.base_num) / len(sentences))
        threshold = float(np.quantile(gamma, alpha))
        boundaries = self._identify_boundaries(gamma, threshold)
        chunks = self._create_initial_chunks(sentences, boundaries)
        return self._enforce_length_constraints(chunks)

    # ---------- 步骤 1：切句 ----------
    def _split_into_sentences(self, text: str) -> list:
        raw = re.split(r"[。！？；;！\n]+", text)
        sents = []
        for s in raw:
            s = s.strip()
            if len(s) > 5:  # 过滤长度 ≤5 的碎片
                sents.append(s)
        return sents

    # ---------- 步骤 2：语义差异度 ----------
    def _compute_semantic_discrepancy(self, sentences) -> np.ndarray:
        vecs = self.emb.embed_texts(sentences)
        # 相邻句子余弦相似度 → 差异度
        sims = np.sum(vecs[:-1] * vecs[1:], axis=1)  # 已归一化，内积即余弦
        gamma = 1.0 - sims
        # 处理极端：全部相同 → 均匀差异
        if float(np.max(gamma) - np.min(gamma)) < 1e-9:
            gamma = np.full_like(gamma, 0.5)
        return gamma

    # ---------- 步骤 3/4：边界识别 ----------
    def _identify_boundaries(self, gamma, threshold) -> list:
        # 差异度超过阈值的相邻点 → 语义边界（返回句子索引）
        return [i for i, g in enumerate(gamma) if g > threshold]

    # ---------- 步骤 4：初始分块 ----------
    def _create_initial_chunks(self, sentences, boundaries) -> list:
        chunks = []
        start = 0
        for b in boundaries + [len(sentences)]:
            seg = sentences[start:b]
            if seg:
                chunks.append("".join(seg))
            start = b
        return chunks

    # ---------- 步骤 5：长度约束 ----------
    def _enforce_length_constraints(self, chunks) -> list:
        final = []
        buffer = ""
        for c in chunks:
            if len(c) > self.max_len:
                # 超长块二次切分（按句号粗切 + 硬截断兜底）
                final.extend(self._split_long_chunk(c))
            else:
                if buffer and len(buffer) + len(c) > self.max_len:
                    final.append(buffer)
                    buffer = c
                else:
                    buffer += c
        if buffer:
            final.append(buffer)
        # 过滤过短碎片
        return [c for c in final if len(c) >= self.min_len]

    def _split_long_chunk(self, chunk) -> list:
        sub = re.split(r"(?<=[。！？；])", chunk)
        parts, cur = [], ""
        for s in sub:
            if len(cur) + len(s) > self.max_len and cur:
                parts.append(cur)
                cur = s
            else:
                cur += s
        if cur:
            parts.append(cur)
        # 硬截断兜底
        hard = []
        for p in parts:
            while len(p) > self.max_len:
                hard.append(p[: self.max_len])
                p = p[self.max_len:]
            if p:
                hard.append(p)
        return hard

    # ---------- 批量分块 + 缓存 ----------
    def chunk_document(self, text: str, doc_id="", clause_no="", page_no=0) -> list:
        """分块并挂载元数据，直接对接 kb_chunks 表结构。"""
        chunks = self.split_text(text)
        return [
            {
                "doc_id": doc_id,
                "clause_no": clause_no,
                "chunk_text": c,
                "page_no": page_no,
            }
            for c in chunks
        ]
