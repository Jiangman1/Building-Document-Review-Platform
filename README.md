# Building-Document-Review-Platform

> 建筑文档智能合规审查平台 · 面向施工方案、技术交底、监理意见书的 AI 审查系统

把"翻规范、查条文、写意见"这件耗时数天的事，压缩到分钟级初审 + 人工复核。系统以建筑规范条文库为"AI 外脑"，自动生成审查问询、检索依据条文、定位合规偏差、给出修订建议，每一条结论都能追溯到具体规范条文。

---

## 一、项目简介

**核心定位**：面向**施工交底文档、专项施工方案、监理审查意见书**等建筑文本类文档的 RAG 智能合规审查系统。

**解决什么问题**

| 行业痛点 | 现状 | 本系统对策 |
|:--|:--|:--|
| 人工审查慢 | 43 万㎡项目单份方案审核 3~5 天 | 分钟级 AI 初审，并行处理 |
| 强条漏检率高 | 某省级审图中心漏检率曾达 28% | 知识引导细粒度检索 + 全量条文覆盖 |
| 质量依赖经验 | 中小企业方案首次过审率不足 60% | 统一审查标准 + 条文级溯源 |
| 通用大模型幻觉 | 缺乏建筑领域知识，结论不可信 | RAG 知识外脑 + 无来源不输出 |
| 数据安全顾虑 | 施工方案含专利工法，云端有泄露风险 | 支持本地 Ollama 部署，数据不出内网 |

**技术基因**：基于开源项目 CDDRS（生成式知识引导的建筑文档审查）改造，继承**动态语义分块 + GKGR 知识引导检索**两大算法创新，并工程化为可部署、可评测、可闭环的产品。

---

## 二、核心能力

### 1. 智能审查（分钟级）
上传文档 → 自动生成审查问询 → 知识引导检索规范条文 → 偏差检测 → 修订建议，全流程自动完成。
输出按"**问题描述 + 风险等级 + 依据标准条文 + 建议措施**"四要素结构化生成，可直接导出。

### 2. AI 答疑（带溯源）
工程师用自然语言提问，系统基于规范知识库回答，并附带引用的规范条文编号，**无依据不输出**。

### 3. 人工四色复核闭环
AI 初审结果进入工作台，审查员用四色标记逐条确认：

| 标记 | 含义 | 作用 |
|:--:|:--|:--|
| ✓ | 采纳 | 确认有效 |
| ! | 修改 | 结论需修正 |
| ? | 待确认 | 需补充资料 |
| ⊘ | 误报 | 自动回流评测集，指导后续调参（数据飞轮） |

### 4. 规范版本时效校验
引用条文自动核验现行有效版本，已作废规范（如 GB50661-2011 → 2023）检索时自动过滤，历史版本可追溯。

### 5. 多格式文档解析
支持 **PDF / DOCX / MD / TXT**，含 OCR 预处理链路。

---

## 三、系统组成

| 模块 | 能力 |
|:--|:--|
| **审查工作台** | 上传待审文档、查看审查进度与结果、四色复核 |
| **知识库管理** | 规范条文上传入库、重建索引、版本状态管理 |
| **AI 答疑助手** | 自然语言提问，带条文溯源的权威解答 |
| **报告中心** | 审查报告生成、导出、后台管理（用户/权限/备份/日志） |

**技术栈**：Flask（后端 REST API）· Streamlit（前端工作台）· SQLite（轻量数据库）· FAISS/TF-IDF（向量检索）· DeepSeek / Ollama / Mock（大模型三模式可插拔）

**部署门槛**：单机 2C4G 即可跑通，无需 GPU。

---

## 四、快速开始

### 方式一：一键脚本（Windows）

```bat
deploy.bat       :: 首次部署：建 venv + 装依赖 + 建索引
start_all.bat    :: 日常启动：Flask(5000) + Streamlit(18501)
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

> 提示：`.env` 由 `.env.example` 复制而来，所有配置项均可用系统环境变量覆盖。

---

## 五、大模型接入（三模式可插拔）

编辑 `.env`，改一行即切换：

| 模式 | 配置值 | 适用场景 |
|:--|:--|:--|
| **Mock（默认）** | `ZY_LLM_PROVIDER=mock` | 规则引擎零成本跑通全链路，无需网络，适合演示与开发 |
| **DeepSeek 云端** | `ZY_LLM_PROVIDER=deepseek` | 填入 `DEEPSEEK_API_KEY`，走 OpenAI 兼容接口，效果最好 |
| **Ollama 本地** | `ZY_LLM_PROVIDER=ollama` | 数据不出内网，适合涉密/专利工法场景 |

嵌入模型同理：`ZY_EMBEDDING_PROVIDER=tfidf`（默认，零下载）或 `bge`（BGE-m3，约 2GB，ModelScope 镜像自动下载）。

---

## 六、项目结构

```
Building-Document-Review-Platform/
├── app/                     # 应用层
│   ├── server.py            # Flask 入口
│   ├── ui.py                # Streamlit 前端入口
│   ├── config.py            # 全局配置（.env 加载）
│   ├── db.py                # SQLite 数据访问层
│   ├── ui_client.py         # 前端 API 客户端
│   ├── routes/              # REST 接口
│   │   ├── review_api.py    # 审查任务（上传/发起/进度/结果/反馈）
│   │   ├── kb_api.py        # 知识库（上传/重建/检索/版本）
│   │   ├── qa_api.py        # AI 答疑（溯源）
│   │   └── admin_api.py     # 后台管理（用户/权限/备份/导入导出/日志）
│   └── ui_pages/            # 前端页面
│       ├── review_workbench.py   # 审查工作台（四色复核）
│       ├── kb_manager.py         # 知识库管理
│       ├── qa_assistant.py       # AI 答疑助手
│       └── report_center.py      # 报告中心 + 后台管理
├── engine/                  # 审查引擎层
│   ├── llm_module.py        # 大模型适配（Mock / DeepSeek / Ollama）
│   ├── embedding_module.py  # 嵌入适配（TF-IDF / BGE）
│   ├── document_processor.py# 多格式解析（PDF/DOCX/MD/TXT + OCR）
│   ├── dynamic_chunker.py   # 动态语义分块
│   ├── gkgr_retriever.py    # GKGR 知识引导检索
│   ├── key_info_extractor.py# 三级关键信息提取（0.5/0.3/0.2）
│   ├── query_generator.py   # 双阶段审查问询生成
│   ├── error_analyzer.py    # 偏差检测
│   ├── revision_generator.py# 修订建议生成
│   └── review_pipeline.py   # 审查流水线编排
├── data/
│   ├── raw_docs/            # 待审文档上传目录
│   ├── knowledge_base/      # 规范知识库（8 部规范）
│   ├── chunks_cache/        # 分块缓存
│   └── embeddings_cache/    # 嵌入缓存
├── db/zhiyun.db             # SQLite 数据库（首次运行自动建库）
├── tests/
│   ├── eval_benchmark.py    # 效果评测（Recall@5 / 命中率 / 幻觉率）
│   ├── smoke_test.py        # 端到端冒烟测试
│   └── golden_set.json      # 人工标注评测集
├── build_kb.py              # 知识库构建脚本
├── requirements.txt
├── .env.example
├── start_all.bat            # 一键启动
└── deploy.bat               # 部署初始化
```

---

## 七、核心算法

1. **动态语义分块**：正则切句 → 相邻句语义差异度 `γ = 1 - cos` → 动态阈值 `α = max(0.1, (n-基准块数)/n)`，`threshold = np.quantile(γ, α)` → 差异点分块 → 长度约束（512/50）。
2. **GKGR 知识引导检索**：三级关键信息（标题 0.5 / 正文 0.3 / 关键词 0.2）→ 语义 + 关键词融合评分 `score = λ·sem + (1-λ)·kw` → top-K → LLM 重排序。
3. **四色复核闭环**：✓ 采纳 / ! 修改 / ? 待确认 / ⊘ 误报 → ⊘ 自动回流 `golden_set.json` 指导调参（数据飞轮）。
4. **版本时效校验**：引用条文自动核验现行有效版本，作废规范检索自动过滤、历史可追溯。

---

## 八、效果评测

```bash
venv/Scripts/python.exe tests/eval_benchmark.py
# 输出 Recall@5 / 命中率 / 条文匹配率，对照目标（≥0.85 / ≥0.90）
```

端到端验证：

```bash
venv/Scripts/python.exe tests/smoke_test.py
# 覆盖：登录 → 知识库检索 → 文档上传 → 发起审查 → 进度轮询 → 结果获取 → 四色反馈 → AI 答疑
```

---

## 九、说明

- 内置规范语料为**演示用示例条文**（节选条文精神编写），正式使用请通过 `/api/kb/upload` 导入规范原文（支持按"条文号 + 内容"自动解析）。
- 本仓库已配置 `.gitignore`，不包含虚拟环境、模型缓存、本地数据库与日志；clone 后复制 `.env.example` 为 `.env` 即可开始配置。
- 更多技术细节见项目文档：《开发技术架构与功能配置指南》《项目实施方案》《技术可行性报告》《市场调研报告》。
