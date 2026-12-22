# -*- coding: utf-8 -*-
"""
智审云筑 - 知识库构建脚本
============================
扫描 data/knowledge_base/ 下各规范目录的 .txt 语料：
条文解析 → 动态语义分块 → 入库(kb_chunks/kb_docs) → 重建检索索引。

用法：
    venv/Scripts/python.exe build_kb.py            # 全量构建
    venv/Scripts/python.exe build_kb.py --doc gb50016-2018   # 单部规范
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app import config, db                       # noqa: E402
from engine.dynamic_chunker import DynamicSemanticChunker  # noqa: E402
from engine.embedding_module import EmbeddingFactory      # noqa: E402

# 条文号正则：第?1 / 1.1 / 1.1.1 开头
CLAUSE_PATTERN = re.compile(r"(?m)^(第?\d+(?:\.\d+){0,3}\s*条?[\s　]*)")


def parse_clauses(raw: str):
    matches = list(CLAUSE_PATTERN.finditer(raw))
    clauses = []
    if not matches:
        return [{"clause_no": "", "text": raw.strip()}] if raw.strip() else []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        text = raw[m.end():end].strip()
        if text:
            clauses.append({"clause_no": m.group(1).strip(), "text": text})
    return clauses


def build(doc_id=None):
    db.init_db()
    emb = EmbeddingFactory.create()
    chunker = DynamicSemanticChunker(emb)

    kb_root = config.KB_DIR
    targets = [doc_id] if doc_id else sorted(p.name for p in kb_root.iterdir() if p.is_dir())
    total_chunks = 0

    for name in targets:
        d = kb_root / name
        if not d.is_dir():
            print(f"[跳过] {name} 目录不存在")
            continue
        txt_files = sorted(d.glob("*.txt"))
        if not txt_files:
            print(f"[跳过] {name} 无 txt 语料")
            continue
        all_chunks = []
        for fp in txt_files:
            raw = fp.read_text(encoding="utf-8", errors="ignore")
            # 跳过说明行
            raw = re.sub(r"【.*?】", "", raw)
            clauses = parse_clauses(raw)
            for c in clauses:
                cks = chunker.chunk_document(
                    c["text"], doc_id=name, clause_no=c["clause_no"], page_no=0
                )
                for ck in cks:
                    ck["doc_version"] = name.split("-")[-1] if "-" in name else ""
                    all_chunks.append(ck)
        if not all_chunks:
            print(f"[跳过] {name} 解析出 0 条文")
            continue
        # 先清旧再写新（增量重建语义）
        with db.db_session() as conn:
            conn.execute("DELETE FROM kb_chunks WHERE doc_id=?", (name,))
        db.insert_kb_chunks(all_chunks)
        db.upsert_kb_doc(name, name, name.split("-")[-1] if "-" in name else "", clause_cnt=len(clauses))
        total_chunks += len(all_chunks)
        print(f"[入库] {name}: {len(clauses)} 条文 → {len(all_chunks)} 分块")

    # 重建检索索引
    try:
        from engine.gkgr_retriever import GKGRRetriever
        r = GKGRRetriever(emb_model=emb)
        print(f"[索引] 检索器就绪，活动分块 {len(r._kb_texts)}")
    except Exception as e:
        print(f"[索引] 警告: {e}")

    print(f"[完成] 总计 {total_chunks} 个分块入库")
    return total_chunks


if __name__ == "__main__":
    doc = None
    if "--doc" in sys.argv:
        doc = sys.argv[sys.argv.index("--doc") + 1]
    build(doc)
