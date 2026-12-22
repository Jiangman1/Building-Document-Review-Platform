# -*- coding: utf-8 -*-
"""
AI 答疑接口：RAG 检索 + LLM 生成 + 逐句溯源
POST /api/qa/ask   body: {question}
"""
from flask import Blueprint, jsonify, request

from app import db
from engine.review_pipeline import pipeline

qa_api = Blueprint("qa_api", __name__, url_prefix="/api/qa")


@qa_api.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"ok": False, "msg": "缺少 question"}), 400

    # 1) GKGR 检索（带 LLM 重排序）
    hits = pipeline.retriever.retrieve(question, top_k=4, use_rerank=True)

    # 2) 组装证据文本
    evidence = "\n".join(
        f"【{h['doc_id']} {h['clause_no']}】{h['chunk_text']}" for h in hits
    ) if hits else "（知识库中未检索到相关条文）"

    # 3) LLM 生成
    try:
        answer = pipeline.llm.answer_question(question, evidence)
    except Exception as e:
        answer = f"（LLM 调用失败: {e}）"

    # 4) 溯源标签（每条文来源）
    sources = pipeline.retriever.format_sources(hits)

    db.log_qa(question, answer, sources, pipeline.llm.name)
    return jsonify({
        "ok": True,
        "question": question,
        "answer": answer,
        "sources": sources,
        "provider": pipeline.llm.name,
        "evidence": evidence,
    })
