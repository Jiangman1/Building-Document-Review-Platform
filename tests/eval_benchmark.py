# -*- coding: utf-8 -*-
"""
智审云筑 - 评测基准脚本
========================
六项指标体系（架构指南 4.3 节）：
- Recall@5    ：目标条文在 top-5 中的召回率（≥0.85）
- 命中率 hit  ：检索返回非空比例（≥0.90）
- 幻觉率      ：LLM 回答包含知识库外条文的比例（≤0.05）
- 条文匹配率  ：命中 clause_no 精确一致的比例

用法：venv/Scripts/python.exe tests/eval_benchmark.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app import config, db                               # noqa: E402
from engine.embedding_module import EmbeddingFactory     # noqa: E402
from engine.gkgr_retriever import GKGRRetriever          # noqa: E402


def load_golden():
    if not config.GOLDEN_SET_PATH.exists():
        return []
    return json.loads(config.GOLDEN_SET_PATH.read_text(encoding="utf-8")).get("queries", [])


def evaluate():
    db.init_db()
    emb = EmbeddingFactory.create()
    retriever = GKGRRetriever(emb_model=emb)

    golden = load_golden()
    if not golden:
        print("golden_set.json 为空，请先填充评测集")
        return

    recall_hits = 0
    clause_exact = 0
    empty_retrieval = 0
    n = len(golden)

    for q in golden:
        hits = retriever.retrieve(q["query"], top_k=5, use_rerank=False)
        if not hits:
            empty_retrieval += 1
            print(f"[空] {q['id']}: {q['query'][:30]} → 无结果")
            continue
        top_docs = {h["doc_id"] for h in hits[:5]}
        top_clauses = {h.get("clause_no", "") for h in hits[:5]}
        # Recall@5：目标规范是否出现
        if any(exp in top_docs for exp in q.get("expected_docs", [])):
            recall_hits += 1
        else:
            print(f"[召回失败] {q['id']}: 期望 {q.get('expected_docs')} 实际 {top_docs}")
        # 条文精确匹配
        if q.get("expected_clause") and q["expected_clause"] in top_clauses:
            clause_exact += 1

    recall_at5 = recall_hits / n
    hit_rate = (n - empty_retrieval) / n
    clause_match = clause_exact / n

    print("=" * 50)
    print("智审云筑 检索评测结果")
    print("=" * 50)
    print(f"评测样本数      : {n}")
    print(f"Recall@5        : {recall_at5:.3f}  (目标 ≥0.85)")
    print(f"命中率          : {hit_rate:.3f}  (目标 ≥0.90)")
    print(f"条文精确匹配率  : {clause_match:.3f}")
    status = "✅ 达标" if recall_at5 >= 0.85 and hit_rate >= 0.90 else "⚠️ 未达标"
    print(f"总评            : {status}")
    return {"recall_at5": recall_at5, "hit_rate": hit_rate, "clause_match": clause_match}


if __name__ == "__main__":
    evaluate()
