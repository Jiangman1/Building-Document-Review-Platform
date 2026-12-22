# -*- coding: utf-8 -*-
"""
智审云筑 - 嵌入模块（BGE-m3 主 / TF-IDF 降级）
================================================
BaseEmb 抽象 → TfidfEmbedding（默认，零下载即刻可用）/ BGEEmbedding（约2GB，ModelScope 镜像）。
统一契约：embed_texts(list[str]) -> np.ndarray (n, dim)；embed_query(str) -> (dim,)。
环境变量切换：ZY_EMBEDDING_PROVIDER = tfidf | bge
"""
import hashlib
import os
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np

from app import config


class BaseEmb(ABC):
    dim = 0

    @abstractmethod
    def embed_texts(self, texts):
        """批量编码，返回 (n, dim) 归一化向量。"""

    def embed_query(self, text):
        vec = self.embed_texts([text])[0]
        return vec

    def cache_path(self, texts_key):
        """预计算缓存指纹（知识库版本 + 语料哈希）。"""
        h = hashlib.md5(texts_key.encode()).hexdigest()[:12]
        return config.EMB_CACHE_DIR / f"emb_{self.__class__.__name__.lower()}_{h}.npy"


class TfidfEmbedding(BaseEmb):
    """TF-IDF 降级嵌入：jieba 分词 + L2 归一化。零下载、即刻可用，中文建筑术语友好。"""

    dim = 512  # 由词汇表决定，此处为名义维度

    def __init__(self):
        import jieba
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.jieba = jieba
        self._TfidfVectorizer = TfidfVectorizer
        self._vectorizer = None
        self._vocab_size = 0

    def _build(self, texts):
        if self._vectorizer is None:
            self._vectorizer = self._TfidfVectorizer(
                tokenizer=lambda s: [w for w in self.jieba.cut(s) if len(w.strip()) > 1],
                max_features=512,
                sublinear_tf=True,
            )
            self._vectorizer.fit(texts)
            self._vocab_size = len(self._vectorizer.vocabulary_)
            self.dim = self._vocab_size

    def embed_texts(self, texts):
        self._build(texts)
        X = self._vectorizer.transform(texts).toarray()
        # L2 归一化（等价余弦）
        norms = np.linalg.norm(X, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return X / norms


class BGEEmbedding(BaseEmb):
    """BGE-m3：多语种长文本。ModelScope 国内镜像优先，失败回退 HuggingFace。"""

    dim = 1024

    def __init__(self):
        self._model = None
        self._tok = None

    def _load(self):
        if self._model is not None:
            return
        # 优先使用本地已有 HF 缓存（BGE-m3 已下载到 model_cache），避免 snapshot_download 强制联网
        local = Path(config.BGE_CACHE_DIR) / "models" / "BAAI--bge-m3" / "snapshots" / "master"
        if not (local / "config.json").exists() or not ((local / "pytorch_model.bin").exists() or (local / "model.safetensors").exists()):
            try:
                from huggingface_hub import snapshot_download
                local = snapshot_download(config.BGE_MODEL_NAME, cache_dir=str(config.BGE_CACHE_DIR))
            except Exception:
                from modelscope import snapshot_download
                local = snapshot_download(config.BGE_MODELSCOPE, cache_dir=str(config.BGE_CACHE_DIR))
        from sentence_transformers import SentenceTransformer
        self._model = SentenceTransformer(str(local))

    def embed_texts(self, texts):
        self._load()
        return self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)


class EmbeddingFactory:
    @staticmethod
    def create(name=None):
        name = (name or config.EMBEDDING_PROVIDER).lower()
        if name == "bge":
            return BGEEmbedding()
        return TfidfEmbedding()
