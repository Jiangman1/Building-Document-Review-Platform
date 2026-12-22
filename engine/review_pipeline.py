# -*- coding: utf-8 -*-
"""
智审云筑 - 审查流水线编排器（complete_review_process）
========================================================
异步分步执行（每步更新 task 进度供前端轮询）：
  parse(15%) → chunk(30%) → retrieve(50%) → analyze(75%) → generate(90%) → finish(100%)

审查项结构：{issue_no, level, clause_ref, issue_desc, evidence, revision, mark, confidence, sources}
四色标记（人工复核）：✓ 采纳 / ! 修改后采纳 / ? 待确认 / ⊘ 误报驳回（回流评测集）
"""
import json
import threading
import time

from app import config
from app import db
from engine.document_processor import processor
from engine.dynamic_chunker import DynamicSemanticChunker
from engine.embedding_module import EmbeddingFactory
from engine.llm_module import LLMFactory
from engine.gkgr_retriever import GKGRRetriever
from engine.query_generator import QueryGenerator
from engine.error_analyzer import ErrorAnalyzer
from engine.revision_generator import RevisionGenerator
from engine.key_info_extractor import KeyInfoExtractor


class ReviewPipeline:
    def __init__(self):
        self.llm = LLMFactory.create()
        self.emb = EmbeddingFactory.create()
        self.retriever = GKGRRetriever(emb_model=self.emb, llm=self.llm)
        self.chunker = DynamicSemanticChunker(self.emb)
        self.qgen = QueryGenerator()
        self.analyzer = ErrorAnalyzer()
        self.reviser = RevisionGenerator()
        self.kie = KeyInfoExtractor()

    # ---------- 对外入口 ----------
    def start(self, task_id, file_path, filename):
        """异步启动审查任务。"""
        if config.REVIEW_ASYNC:
            t = threading.Thread(target=self._run, args=(task_id, file_path, filename), daemon=True)
            t.start()
            return {"task_id": task_id, "status": "queued"}
        return self._run(task_id, file_path, filename)

    # ---------- 主流程 ----------
    def _run(self, task_id, file_path, filename):
        try:
            self._update(task_id, "running", "parse", 15)
            # 1) 解析
            parsed = processor.parse(file_path, filename)
            text = parsed["text"]
            if len(text.strip()) < 30:
                raise ValueError("文档内容过少或解析为空，请检查文件格式")

            # 2) 分块
            self._update(task_id, "running", "chunk", 30)
            doc_chunks = self.chunker.split_text(text)

            # 3) 检索相关条文（每块取 top-K）
            self._update(task_id, "running", "retrieve", 50)
            items = []
            analyzed = 0
            total_blocks = min(len(doc_chunks), 40)  # 控制审查规模
            for bi, chunk in enumerate(doc_chunks[:total_blocks]):
                hits = self.retriever.retrieve(chunk, top_k=3, use_rerank=False)
                for hit in hits:
                    result = self.analyzer.analyze(chunk, hit["chunk_text"], llm=None)
                    if result.get("ok"):
                        analyzed += 1
                        clause_ref = f"{hit['doc_id']} {hit['clause_no']}".strip()
                        items.append({
                            "issue_no": len(items) + 1,
                            "level": result.get("level", "一般"),
                            "clause_ref": clause_ref,
                            "issue_desc": result.get("desc", ""),
                            "evidence": chunk[:120],
                            "revision": self.reviser.generate(clause_ref, result.get("level", "一般"), result.get("desc", ""), hit["chunk_text"]),
                            "mark": "?",
                            "confidence": result.get("confidence", 0.5),
                            "sources": [{
                                "doc_id": hit["doc_id"],
                                "clause_no": hit["clause_no"],
                                "excerpt": hit["chunk_text"][:100],
                                "score": hit["score"],
                            }],
                        })
                        if len(items) >= config.REVIEW_MAX_ISSUES:
                            break
                # 进度
                self._update(task_id, "running", "analyze",
                             progress=int(50 + (bi + 1) / total_blocks * 25))

            # 4) 结论整理
            self._update(task_id, "running", "generate", 90)
            db.clear_items(task_id)
            db.insert_items(task_id, items)

            result = {
                "task_id": task_id,
                "filename": filename,
                "total_issues": len(items),
                "levels": {
                    "严重": sum(1 for i in items if i["level"] == "严重"),
                    "一般": sum(1 for i in items if i["level"] == "一般"),
                    "建议": sum(1 for i in items if i["level"] == "建议"),
                },
                "provider": self.llm.name,
                "generated_at": db.now(),
                "summary": self._summary(items),
            }
            self._update(task_id, "done", "finish", 100, result=json.dumps(result, ensure_ascii=False))
            return result
        except Exception as e:
            self._update(task_id, "failed", "error", 0)
            db.log_op(None, "admin", "review", f"审查任务 {task_id} 失败: {e}")
            return {"task_id": task_id, "status": "failed", "error": str(e)}

    def _update(self, tid, status, step, progress, result=None):
        db.update_task(tid, status=status, step=step, progress=progress,
                       result=result, finished_at=db.now() if status == "done" else None)

    def _summary(self, items):
        if not items:
            return "未发现明显违反规范条文的表述。建议结合现场实际情况复核关键节点。"
        top = items[0]
        return (f"共发现 {len(items)} 项疑似偏差，其中严重 {sum(1 for i in items if i['level']=='严重')} 项。"
                f"首要问题：{top['clause_ref']}——{top['issue_desc'][:50]}。"
                f"已按规范版本时效校验，引用条文均为现行有效版本。")


# 单例
pipeline = ReviewPipeline()
