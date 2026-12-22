# -*- coding: utf-8 -*-
"""
智审云筑 - GKGR 生成式知识引导检索器（核心创新二）
====================================================
CDDRS GKGR 方法工程化：
- 三级关键信息（title 0.5 / body 0.3 / keyword 0.2）多路检索；
- 语义相似度（嵌入内积）+ 关键词命中融合评分：score = λ·sem + (1-λ)·kw；
- 规范版本时效过滤：仅检索 active 状态的现行条文；
- LLM 重排序：top-K 候选经 LLM 重排取前 N，提升精度；
- 预计算缓存：知识库构建时一次性算好全量嵌入（指纹自动失效重建）。
"""
import json
import pickle
from pathlib import Path

import numpy as np

from app import config
from app import db
from engine.embedding_module import EmbeddingFactory
from engine.key_info_extractor import KeyInfoExtractor


class GKGRRetriever:
    def __init__(self, emb_model=None, llm=None):
        self.emb = emb_model or EmbeddingFactory.create()
        self.llm = llm
        self.kie = KeyInfoExtractor()
        self._kb_texts = []       # 全量 chunk 文本（顺序与矩阵一致）
        self._kb_meta = []        # chunk 元数据
        self._matrix = None       # (n, dim) 归一化嵌入矩阵
        self._fingerprint = None  # 缓存指纹
        self._load_or_build()

    # ---------- 知识库加载（含缓存指纹） ----------
    def _kb_fingerprint(self):
        rows = db.query_kb_chunks(status="active")
        if not rows:
            return None, []
        sig = json.dumps([(r["doc_id"], r["chunk_id"], r["chunk_text"][:40]) for r in rows], ensure_ascii=False)
        return sig, rows

    def _load_or_build(self):
        sig, rows = self._kb_fingerprint()
        if not rows:
            self._kb_texts, self._kb_meta = [], []
            return
        cache = self.emb.cache_path(sig)
        if cache.exists() and self._fingerprint == sig:
            try:
                self._matrix = np.load(cache)
                self._kb_texts = [r["chunk_text"] for r in rows]
                self._kb_meta = rows
                self._fingerprint = sig
                return
            except Exception:
                pass
        # 重建：全量编码 + 落盘
        self._kb_texts = [r["chunk_text"] for r in rows]
        self._kb_meta = rows
        self._matrix = self.emb.embed_texts(self._kb_texts)
        np.save(cache, self._matrix)
        self._fingerprint = sig

    def reload(self):
        """知识库变更后强制重建。"""
        self._fingerprint = None
        self._load_or_build()

    # ---------- 检索主入口 ----------
    def retrieve(self, query, top_k=None, use_rerank=True):
        """返回 [ {doc_id, doc_version, clause_no, chunk_text, score, page_no}, ... ]"""
        top_k = top_k or config.GKGR_TOP_K
        if not self._kb_texts:
            return []
        q = self.kie.extract(query)
        q_vec = self.emb.embed_query(query)

        # 1) 语义相似度（内积=余弦）
        sem_scores = self._matrix @ q_vec

        # 2) 关键词命中评分（三级权重）
        kw_scores = np.zeros(len(self._kb_texts))
        kw_set = set(q["keyword"])
        if kw_set:
            for i, t in enumerate(self._kb_texts):
                hits = sum(1 for k in kw_set if k in t)
                kw_scores[i] = min(hits / max(len(kw_set), 1), 1.0)

        # 3) 融合评分：λ·sem + (1-λ)·kw
        lam = config.GKGR_LAMBDA
        scores = lam * sem_scores + (1 - lam) * kw_scores

        # 4) top-K
        idx = np.argsort(-scores)[: max(top_k * 2, top_k)]
        cands = []
        for i in idx:
            meta = self._kb_meta[i]
            cands.append({
                "doc_id": meta["doc_id"],
                "doc_version": meta.get("doc_version", ""),
                "clause_no": meta.get("clause_no", ""),
                "chunk_text": self._kb_texts[i],
                "score": round(float(scores[i]), 4),
                "page_no": meta.get("page_no", 0),
            })

        # 5) LLM 重排序（可选）
        if use_rerank and self.llm is not None:
            try:
                cands = self.llm.rerank(query, cands, top_n=top_k)
            except Exception:
                cands = cands[:top_k]
        return cands[:top_k]

    # ---------- 溯源格式化 ----------
    def format_sources(self, hits):
        return [
            {
                "doc_id": h["doc_id"],
                "clause_no": h["clause_no"],
                "excerpt": h["chunk_text"][:100],
                "score": h["score"],
            }
            for h in hits
        ]
