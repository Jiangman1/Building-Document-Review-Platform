# -*- coding: utf-8 -*-
"""
智审云筑 - 全局配置
================================
所有可调参数集中于此，与环境变量协同（.env / 系统环境变量优先级最高）。
遵循架构指南：模型路径 / API Key / 阈值参数全部可配置。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # zhiyun-review/


def _load_dotenv(path=None):
    """极简 .env 加载（无第三方依赖）：KEY=VALUE 逐行，支持 # 注释。"""
    p = Path(path) if path else BASE_DIR / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip("'\"")
        os.environ.setdefault(k, v)


_load_dotenv()

# ---------------- 路径基线 ----------------
BASE_DIR = Path(__file__).resolve().parent.parent          # zhiyun-review/
APP_DIR = Path(__file__).resolve().parent                  # zhiyun-review/app/
DATA_DIR = BASE_DIR / "data"
DB_DIR = BASE_DIR / "db"
TEST_DIR = BASE_DIR / "tests"

DB_PATH = os.getenv("ZY_DB_PATH", str(DB_DIR / "zhiyun.db"))
UPLOAD_DIR = DATA_DIR / "raw_docs"
KB_DIR = DATA_DIR / "knowledge_base"
CHUNK_CACHE_DIR = DATA_DIR / "chunks_cache"
EMB_CACHE_DIR = DATA_DIR / "embeddings_cache"
REPORT_DIR = DATA_DIR / "reports"

for _d in (UPLOAD_DIR, KB_DIR, CHUNK_CACHE_DIR, EMB_CACHE_DIR, REPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------- 服务端口 ----------------
FLASK_HOST = os.getenv("ZY_FLASK_HOST", "127.0.0.1")
FLASK_PORT = int(os.getenv("ZY_FLASK_PORT", "5000"))
STREAMLIT_PORT = int(os.getenv("ZY_STREAMLIT_PORT", "18501"))

# ---------------- 大模型（三 Provider 可插拔） ----------------
# provider: mock | deepseek | ollama
LLM_PROVIDER = os.getenv("ZY_LLM_PROVIDER", "mock")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
LLM_TEMPERATURE = float(os.getenv("ZY_LLM_TEMPERATURE", "0.1"))
LLM_TIMEOUT = int(os.getenv("ZY_LLM_TIMEOUT", "60"))
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# ---------------- 嵌入模型（BGE-m3 主 / TF-IDF 降级） ----------------
EMBEDDING_PROVIDER = os.getenv("ZY_EMBEDDING_PROVIDER", "tfidf")   # tfidf | bge
BGE_MODEL_NAME = os.getenv("ZY_BGE_MODEL", "BAAI/bge-m3")
BGE_CACHE_DIR = os.getenv("ZY_BGE_CACHE", str(BASE_DIR / "model_cache"))
# 国内镜像：ModelScope 优先，失败回退 HuggingFace
BGE_MODELSCOPE = os.getenv("ZY_BGE_MODELSCOPE", "AI-ModelScope/bge-m3")

# ---------------- 动态语义分块参数（CDDRS 继承，全面可配） ----------------
CHUNK_MAX_LENGTH = int(os.getenv("ZY_CHUNK_MAX", "512"))
CHUNK_MIN_LENGTH = int(os.getenv("ZY_CHUNK_MIN", "50"))
CHUNK_BASE_NUM = int(os.getenv("ZY_CHUNK_BASE_NUM", "8"))

# ---------------- GKGR 检索参数 ----------------
GKGR_TOP_K = int(os.getenv("ZY_GKGR_TOP_K", "6"))
GKGR_WEIGHTS = {"title": 0.5, "body": 0.3, "keyword": 0.2}   # 三级关键信息权重
GKGR_LAMBDA = float(os.getenv("ZY_GKGR_LAMBDA", "0.5"))      # 语义/关键词融合系数
GKGR_CONFIDENCE_THRESHOLD = float(os.getenv("ZY_CONF_TH", "0.55"))  # 低于此值进入 L4 复核
GKGR_RERANK_N = int(os.getenv("ZY_RERANK_N", "3"))           # LLM 重排序取前 N

# ---------------- 审查流程阈值 ----------------
REVIEW_MAX_ISSUES = int(os.getenv("ZY_MAX_ISSUES", "50"))    # 单文档最多审查项
REVIEW_ASYNC = os.getenv("ZY_REVIEW_ASYNC", "true").lower() == "true"

# ---------------- 安全 / 会话 ----------------
SECRET_KEY = os.getenv("ZY_SECRET_KEY", "zhiyun-review-dev-secret")
TOKEN_EXPIRE_HOURS = int(os.getenv("ZY_TOKEN_EXPIRE_HOURS", "12"))

# ---------------- 评测基准 ----------------
GOLDEN_SET_PATH = TEST_DIR / "golden_set.json"
EVAL_METRICS = ["recall_at5", "hit_rate", "hallucination_rate", "clause_match_rate"]
EVAL_TARGETS = {"recall_at5": 0.85, "hit_rate": 0.90, "hallucination_rate": 0.05}


def get_provider(name: str):
    """延迟导入 Provider 类，避免 mock 环境误装额外依赖。"""
    from engine.llm_module import LLMFactory
    return LLMFactory.create(name or LLM_PROVIDER)
