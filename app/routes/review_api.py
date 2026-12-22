# -*- coding: utf-8 -*-
"""
审查任务接口：上传 / 发起 / 进度 / 结果 / 反馈（四色复核回流）
POST   /api/review/upload
POST   /api/review/start
GET    /api/review/status/{task_id}
GET    /api/review/result/{task_id}
POST   /api/review/feedback
"""
import json
from pathlib import Path

from flask import Blueprint, jsonify, request

from app import config, db
from engine.review_pipeline import pipeline

review_api = Blueprint("review_api", __name__, url_prefix="/api/review")


@review_api.route("/upload", methods=["POST"])
def upload():
    """上传待审文档（PDF/DOCX/MD/TXT）"""
    if "file" not in request.files:
        return jsonify({"ok": False, "msg": "缺少 file 字段"}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"ok": False, "msg": "文件名为空"}), 400
    suffix = Path(f.filename).suffix.lower()
    if suffix not in DocumentProcessor_SUPPORTED():
        return jsonify({"ok": False, "msg": f"不支持类型 {suffix}"}), 400
    dest = config.UPLOAD_DIR / f"{db.new_task_id()}{suffix}"
    f.save(dest)
    size = dest.stat().st_size
    doc_id = db.insert_doc(f.filename, suffix.lstrip("."), size)
    return jsonify({"ok": True, "doc_id": doc_id, "path": str(dest), "filename": f.filename, "size": size})


def DocumentProcessor_SUPPORTED():
    return {".pdf", ".docx", ".md", ".txt"}


@review_api.route("/start", methods=["POST"])
def start():
    """发起审查任务（body: {doc_id, filename, path} 或 {doc_id}）"""
    data = request.get_json(silent=True) or {}
    doc_id = data.get("doc_id")
    if not doc_id:
        return jsonify({"ok": False, "msg": "缺少 doc_id"}), 400
    # 从 documents 表取文件信息
    docs = db.list_docs()
    doc = next((d for d in docs if d["id"] == doc_id), None)
    if not doc:
        return jsonify({"ok": False, "msg": "文档不存在"}), 404
    # 找到实际文件
    candidates = sorted(config.UPLOAD_DIR.glob(f"*{doc['file_type']}"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        return jsonify({"ok": False, "msg": "文件丢失"}), 404
    file_path = candidates[0]  # 简化：同名扩展名取最新
    reviewer = request.headers.get("X-Username", "admin")
    tid = db.create_task(doc_id, doc["filename"], reviewer)
    pipeline.start(tid, file_path, doc["filename"])
    return jsonify({"ok": True, "task_id": tid})


@review_api.route("/status/<task_id>", methods=["GET"])
def status(task_id):
    t = db.get_task(task_id)
    if not t:
        return jsonify({"ok": False, "msg": "任务不存在"}), 404
    return jsonify({"ok": True, "task": t})


@review_api.route("/result/<task_id>", methods=["GET"])
def result(task_id):
    t = db.get_task(task_id)
    if not t:
        return jsonify({"ok": False, "msg": "任务不存在"}), 404
    items = db.get_items(task_id)
    return jsonify({"ok": True, "task": t, "items": items})


@review_api.route("/feedback", methods=["POST"])
def feedback():
    """人工复核反馈：{task_id, item_id, mark, note}  mark ∈ {✓,!,?,⊘}"""
    data = request.get_json(silent=True) or {}
    tid, item_id, mark = data.get("task_id"), data.get("item_id"), data.get("mark")
    if not tid or not item_id or not mark:
        return jsonify({"ok": False, "msg": "缺少 task_id/item_id/mark"}), 400
    if mark not in {"✓", "!", "?", "⊘"}:
        return jsonify({"ok": False, "msg": "mark 非法"}), 400
    reviewer = request.headers.get("X-Username", "admin")
    db.submit_feedback(tid, item_id, mark, data.get("note", ""), reviewer)
    # ⊘ 误报 → 追加到评测集（数据飞轮）
    if mark == "⊘":
        _append_golden_false_positive(tid, item_id, data.get("note", ""))
    return jsonify({"ok": True})


def _append_golden_false_positive(tid, item_id, note):
    """误报样本回流 golden_set.json（负样本标注，兼容 dict 与 list 两种结构）。"""
    import os
    path = config.GOLDEN_SET_PATH
    data = {"meta": {"version": "1.0"}, "queries": [], "false_positive_examples": []}
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
                data.setdefault("false_positive_examples", [])
            elif isinstance(loaded, list):
                data["false_positive_examples"] = loaded
        except Exception:
            pass
    data["false_positive_examples"].append({
        "type": "false_positive",
        "task_id": tid,
        "item_id": item_id,
        "note": note,
        "added_at": db.now(),
    })
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


@review_api.route("/history", methods=["GET"])
def history():
    """审查任务历史列表"""
    return jsonify({"ok": True, "tasks": db.list_tasks()})
