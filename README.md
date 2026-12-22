# 智审云筑 · 建筑文档 RAG 智能审查系统

基于 **CDDRS（生成式知识引导的建筑文档审查）** 算法改造的工程化实现：
**动态语义分块 + GKGR 知识引导检索 + LLM 审查生成 + 人工四色复核闭环 + 规范版本时效校验**。

> 技术栈：Flask（后端）· Streamlit（前端）· SQLite（轻量数据库）· FAISS/TF-IDF（向量检索）· DeepSeek/Ollama/Mock（LLM 三模式）

---

## 一、快速启动

### 方式一：一键脚本（Windows）

```bat
deploy.bat       # 首次部署：建 venv + 装依赖 + 建索引
start_all.bat    # 日常启动：Flask(5000) + Streamlit(18501)
```

### 方式二：手动启动

```bash
# 1. 创建虚拟环境并安装依赖
python -m venv venv
venv/Scripts/python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 构建知识库索引（内置 8 部高频规范示例语料）
venv/Scripts/python.exe build_kb.py

# 3. 启动后端（终端1）
venv/Scripts/python.exe -m app.server

# 4. 启动前端（终端2）
venv/Scripts/python.exe -m streamlit run app/ui.py --server.port 18501
```

浏览器访问 **http://127.0.0.1:18501**（默认账号 `admin / admin123`）。

## 二、LLM 接入方式（三模式可插拔）

编辑 `.env`（由 `.env.example` 复制），改一行即切换：

| 模式 | ZY_LLM_PROVIDER | 说明 |
|:--|:--|:--|
| Mock（默认） | `mock` | 规则引擎，零成本跑通全链路，无需网络 |
| DeepSeek 云端 | `deepseek` | 填入 `DEEPSEEK_API_KEY`，走 OpenAI 兼容 SDK |
| Ollama 本地 | `ollama` | 数据不出内网，专利工法保密场景 |

嵌入模型同理：`ZY_EMBEDDING_PROVIDER=tfidf`（默认零下载）或 `bge`（BGE-m3，约 2GB，ModelScope 镜像自动下载）。

## 三、工程结构

```
zhiyun-review/
├── app/                     # 应用层
│   ├── server.py            # Flask 入口
│   ├── ui.py                # Streamlit 前端入口
│   ├── config.py            # 全局配置（.env 加载）
│   ├── db.py                # SQLite 数据访问层
│   ├── ui_client.py         # 前端 API 客户端
│   ├── routes/              # REST 蓝图
│   │   ├── review_api.py    # 审查任务（上传/发起/进度/结果/反馈）
│   │   ├── kb_api.py        # 知识库（上传/重建/检索/版本）
│   │   ├── qa_api.py        # AI 答疑（溯源）
│   │   └── admin_api.py     # 后台管理（用户/权限/备份/导入导出/日志）
│   └── ui_pages/            # Streamlit 页面
│       ├── review_workbench.py   # 审查工作台（四色复核）
│       ├── kb_manager.py         # 知识库管理
│       ├── qa_assistant.py       # AI 答疑助手
│       └── report_center.py      # 报告中心 + 后台管理
├── engine/                  # L3 审查引擎层
│   ├── llm_module.py        # BaseLLM / MockLLM / DeepSeekLLM / OllamaLLM
│   ├── embedding_module.py  # BaseEmb / TfidfEmbedding / BGEEmbedding
│   ├── document_processor.py# 多格式解析（PDF/DOCX/MD/TXT + OCR兜底）
│   ├── dynamic_chunker.py   # DynamicSemanticChunker 动态语义分块
│   ├── gkgr_retriever.py    # GKGRRetriever 知识引导检索
│   ├── key_info_extractor.py# 三级关键信息提取（0.5/0.3/0.2）
│   ├── query_generator.py   # 双阶段审查问询生成
│   ├── error_analyzer.py    # ErrorAnalyzer 偏差检测
│   ├── revision_generator.py# RevisionGenerator 修订建议
│   └── review_pipeline.py   # 审查流水线编排
├── data/
│   ├── raw_docs/            # 待审文档上传目录
│   ├── knowledge_base/      # 规范知识库（8 部规范，按编号分目录）
│   ├── chunks_cache/        # 分块缓存
│   └── embeddings_cache/    # 嵌入缓存
├── db/zhiyun.db             # SQLite 数据库
├── tests/                   # 评测基准
│   ├── eval_benchmark.py    # Recall@5/命中率/幻觉率评估
│   └── golden_set.json      # 人工标注评测集
├── build_kb.py              # 知识库构建脚本
├── requirements.txt
├── .env.example
├── start_all.bat            # 一键启动
└── deploy.bat               # 部署初始化
```

## 四、核心接口（REST）

| 方法 | 路径 | 说明 |
|:--|:--|:--|
| POST | /api/review/upload | 上传待审文档 |
| POST | /api/review/start | 发起审查（异步） |
| GET | /api/review/status/{task_id} | 进度查询 |
| GET | /api/review/result/{task_id} | 结构化结果 |
| POST | /api/review/feedback | 四色复核反馈（✓!?⊘） |
| POST | /api/kb/upload | 规范条文入库 |
| GET | /api/kb/search?text= | 条文检索（调试） |
| GET | /api/kb/list | 规范列表（版本状态） |
| POST | /api/qa/ask | AI 答疑（带溯源） |
| POST | /api/admin/login | 登录 |
| GET | /api/admin/stats | 系统统计 |
| GET | /api/admin/export | 全量数据导出 |
| POST | /api/admin/restore | 备份恢复 |

## 五、核心算法（CDDRS 继承）

1. **动态语义分块**：正则切句 → 相邻句语义差异度 `γ = 1 - cos` → 动态阈值 `α = max(0.1, (n-基准块数)/n)`，`threshold = np.quantile(γ, α)` → 差异点分块 → 长度约束（512/50）。
2. **GKGR 知识引导检索**：三级关键信息（标题 0.5 / 正文 0.3 / 关键词 0.2）→ 语义+关键词融合评分 `score = λ·sem + (1-λ)·kw` → top-K → LLM 重排序。
3. **四色复核闭环**：✓ 采纳 / ! 修改 / ? 待确认 / ⊘ 误报 → ⊘ 自动回流 `golden_set.json` 指导调参（数据飞轮）。
4. **版本时效校验**：引用条文自动核验现行有效版本，作废规范检索自动过滤、历史可追溯。

## 六、评测

```bash
venv/Scripts/python.exe tests/eval_benchmark.py
# 输出 Recall@5 / 命中率 / 条文匹配率，对照目标（≥0.85 / ≥0.90）
```

> ⚠️ 内置规范语料为**演示用示例条文**（节选条文精神编写），正式使用请导入规范原文（`/api/kb/upload` 支持按"条文号+内容"自动解析）。
# Building-Document-Review-Platform
