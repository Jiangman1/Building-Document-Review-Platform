# -*- coding: utf-8 -*-
"""
知识库管理接口：规范上传 / 重建索引 / 条文检索 / 版本管理
POST   /api/kb/upload         规范文档上传入库（txt/md 源文件或条文 JSON）
POST   /api/kb/rebuild        知识库增量重建（分块+向量化）
GET    /api/kb/search?text=   条文检索（调试用）
GET    /api/kb/list            规范列表（含版本状态）
POST   /api/kb/status          规范版本状态切换（active/deprecated）
DELETE /api/kb/doc/<doc_id>    删除规范
"""
import json
import re
from pathlib import Path

from flask import Blueprint, jsonify, request

from app import config, db
from engine.document_processor import processor
from engine.dynamic_chunker import DynamicSemanticChunker
from engine.embedding_module import EmbeddingFactory
from engine.gkgr_retriever import GKGRRetriever

kb_api = Blueprint("kb_api", __name__, url_prefix="/api/kb")


@kb_api.route("/upload", methods=["POST"])
def upload():
    """规范条文入库。两种方式：
    1) 上传 txt/md 文件（按"条文号+条文内容"格式自动切分）
    2) body JSON: {doc_id, title, version, clauses: [{clause_no, text, page_no}]}
    """
    if "file" in request.files:
        f = request.files["file"]
        doc_id = request.form.get("doc_id", Path(f.filename).stem)
        version = request.form.get("version", doc_id.split("-")[-1] if "-" in doc_id else "2023")
        title = request.form.get("title", doc_id)
        raw = f.read().decode("utf-8", errors="ignore")
        clauses = _parse_clauses(raw)
        if not clauses:
            return jsonify({"ok": False, "msg": "未能从文件中解析出条文"}), 400
    else:
        data = request.get_json(silent=True) or {}
        doc_id = data.get("doc_id", "")
        version = data.get("version", "")
        title = data.get("title", doc_id)
        clauses = data.get("clauses", [])
        if not doc_id or not clauses:
            return jsonify({"ok": False, "msg": "缺少 doc_id 或 clauses"}), 400

    # 分块 + 入库
    emb = EmbeddingFactory.create()
    chunker = DynamicSemanticChunker(emb)
    kb_chunks = []
    for c in clauses:
        for ck in chunker.chunk_document(
            c.get("text", ""), doc_id=doc_id, clause_no=c.get("clause_no", ""), page_no=c.get("page_no", 0)
        ):
            kb_chunks.append(ck)
    db.insert_kb_chunks(kb_chunks)
    db.upsert_kb_doc(doc_id, title, version, clause_cnt=len(clauses))

    # 触发索引重建
    try:
        from engine.review_pipeline import pipeline
        pipeline.retriever.reload()
    except Exception:
        pass
    db.log_op(None, "admin", "kb_op", f"规范 {doc_id} v{version} 入库 {len(clauses)} 条条文 {len(kb_chunks)} 个分块")
    return jsonify({"ok": True, "doc_id": doc_id, "clauses": len(clauses), "chunks": len(kb_chunks)})


def _parse_clauses(raw):
    """按条文号正则切分：^第?数字(数字.数字)* 条 或 数字.数字 开头"""
    pattern = re.compile(r"(?m)^(第?\d+(?:\.\d+){0,3}\s*条?[\s　]*)")
    matches = list(pattern.finditer(raw))
    clauses = []
    if not matches:
        return [{"clause_no": "", "text": raw.strip()}] if raw.strip() else []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        text = raw[m.end():end].strip()
        if text:
            clauses.append({"clause_no": m.group(1).strip(), "text": text})
    return clauses


@kb_api.route("/rebuild", methods=["POST"])
def rebuild():
    """重建索引（增量：已存在的 doc_id 分块先清后建）。"""
    data = request.get_json(silent=True) or {}
    doc_id = data.get("doc_id")
    if doc_id:
        # 仅重建单部规范：从 source 目录读取
        src = config.KB_DIR / doc_id
        if src.exists():
            for fp in src.glob("*.txt"):
                raw = fp.read_text(encoding="utf-8", errors="ignore")
                clauses = _parse_clauses(raw)
                db.insert_kb_chunks([
                    {"doc_id": doc_id, "doc_version": doc_id.split("-")[-1],
                     "clause_no": c["clause_no"], "chunk_text": c["text"], "page_no": 0}
                    for c in clauses
                ])
    try:
        from engine.review_pipeline import pipeline
        pipeline.retriever.reload()
    except Exception as e:
        return jsonify({"ok": False, "msg": f"重建失败: {e}"}), 500
    return jsonify({"ok": True, "total_chunks": db.count_kb_chunks()})


@kb_api.route("/search", methods=["GET"])
def search():
    """条文检索（调试用）：/api/kb/search?text=冬季混凝土养护"""
    text = request.args.get("text", "")
    if not text:
        return jsonify({"ok": False, "msg": "缺少 text"}), 400
    from engine.review_pipeline import pipeline
    hits = pipeline.retriever.retrieve(text, top_k=5, use_rerank=False)
    return jsonify({"ok": True, "hits": hits})


@kb_api.route("/list", methods=["GET"])
def list_docs():
    docs = db.list_kb_docs()
    total = db.count_kb_chunks()
    return jsonify({"ok": True, "docs": docs, "total_chunks": total})


@kb_api.route("/status", methods=["POST"])
def set_status():
    data = request.get_json(silent=True) or {}
    doc_id, status = data.get("doc_id"), data.get("status")
    if not doc_id or status not in {"active", "deprecated"}:
        return jsonify({"ok": False, "msg": "参数错误"}), 400
    db.set_kb_doc_status(doc_id, status)
    try:
        from engine.review_pipeline import pipeline
        pipeline.retriever.reload()
    except Exception:
        pass
    return jsonify({"ok": True})


@kb_api.route("/doc/<doc_id>", methods=["DELETE"])
def delete_doc(doc_id):
    db.delete_kb_doc(doc_id)
    try:
        from engine.review_pipeline import pipeline
        pipeline.retriever.reload()
    except Exception:
        pass
    return jsonify({"ok": True})
