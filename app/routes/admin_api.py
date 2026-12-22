# -*- coding: utf-8 -*-
"""
后台管理接口：数据管理 / 用户管理 / 权限管理 / 日志
POST   /api/admin/login
GET    /api/admin/users            用户列表
POST   /api/admin/users            创建用户
PUT    /api/admin/users/<name>     更新用户（角色/状态）
DELETE /api/admin/users/<name>     删除用户
GET    /api/admin/roles            权限矩阵
GET    /api/admin/logs             操作日志
GET    /api/admin/backup           数据库备份
POST   /api/admin/restore          恢复备份（body: {path}）
GET    /api/admin/export           数据导出（JSON）
POST   /api/admin/import           批量导入（JSON）
GET    /api/admin/stats            系统统计（总览卡片）
"""
import csv
import io
import json

from flask import Blueprint, jsonify, request, Response

from app import config, db

admin_api = Blueprint("admin_api", __name__, url_prefix="/api/admin")


# ---------- 认证 ----------
@admin_api.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    u = db.verify_login(data.get("username", ""), data.get("password", ""))
    if not u:
        return jsonify({"ok": False, "msg": "用户名或密码错误"}), 401
    perms = db.get_perms(u["role"])
    return jsonify({"ok": True, "user": u, "perms": perms})


# ---------- 用户管理 ----------
@admin_api.route("/users", methods=["GET"])
def list_users():
    return jsonify({"ok": True, "users": db.list_users()})


@admin_api.route("/users", methods=["POST"])
def create_user():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"ok": False, "msg": "缺少 username/password"}), 400
    if db.get_user(username):
        return jsonify({"ok": False, "msg": "用户名已存在"}), 409
    db.create_user(username, password, data.get("display_name", ""), data.get("role", "user"))
    return jsonify({"ok": True})


@admin_api.route("/users/<username>", methods=["PUT"])
def update_user(username):
    data = request.get_json(silent=True) or {}
    db.update_user(username, **data)
    return jsonify({"ok": True})


@admin_api.route("/users/<username>", methods=["DELETE"])
def delete_user(username):
    if username == "admin":
        return jsonify({"ok": False, "msg": "不允许删除超级管理员"}), 400
    db.delete_user(username)
    return jsonify({"ok": True})


# ---------- 权限 ----------
@admin_api.route("/roles", methods=["GET"])
def roles():
    return jsonify({"ok": True, "roles": db.list_roles()})


@admin_api.route("/roles", methods=["POST"])
def update_roles():
    """权限矩阵批量更新：body: {role, perms: {perm_review:1, ...}}"""
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    perms = data.get("perms", {})
    if not role or not perms:
        return jsonify({"ok": False, "msg": "参数错误"}), 400
    allowed = {"perm_review", "perm_kb", "perm_qa", "perm_report", "perm_admin", "perm_backup", "perm_user"}
    with db.db_session() as conn:
        for k, v in perms.items():
            if k in allowed:
                conn.execute(f"UPDATE roles SET {k}=? WHERE role=?", (1 if v else 0, role))
    db.log_op(None, "admin", "perm", f"更新角色 {role} 权限")
    return jsonify({"ok": True})


# ---------- 数据管理 ----------
@admin_api.route("/backup", methods=["GET"])
def backup():
    try:
        path = db.backup_db()
        return jsonify({"ok": True, "path": path, "name": path.split("\\")[-1].split("/")[-1]})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 500


@admin_api.route("/restore", methods=["POST"])
def restore():
    data = request.get_json(silent=True) or {}
    path = data.get("path", "")
    if not path:
        return jsonify({"ok": False, "msg": "缺少 path"}), 400
    try:
        db.restore_db(path)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "msg": str(e)}), 500


@admin_api.route("/export", methods=["GET"])
def export():
    """全量数据导出（documents/tasks/items/kb_chunks/qa_log/op_logs）"""
    export_obj = {
        "exported_at": db.now(),
        "documents": db.list_docs(),
        "tasks": db.list_tasks(limit=1000),
        "kb_docs": db.list_kb_docs(),
        "kb_chunks": db.query_kb_chunks(),
        "logs": db.list_logs(limit=1000),
    }
    db.log_op(None, "admin", "export", "导出全量数据")
    resp = Response(
        json.dumps(export_obj, ensure_ascii=False, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=zhiyun_export.json"},
    )
    return resp


@admin_api.route("/import", methods=["POST"])
def import_data():
    """批量导入：body 为导出的 JSON（或 {documents:[], tasks:[], ...}）。"""
    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"ok": False, "msg": "导入内容为空"}), 400
    imported = {"documents": 0, "tasks": 0, "kb_chunks": 0}
    with db.db_session() as conn:
        for d in data.get("documents", []):
            try:
                conn.execute("INSERT OR IGNORE INTO documents (id, filename, file_type, size_bytes, uploader, status, created_at) VALUES (?,?,?,?,?,?,?)",
                             (d["id"], d["filename"], d["file_type"], d.get("size_bytes", 0), d.get("uploader", "admin"), d.get("status", "uploaded"), d.get("created_at", db.now())))
                imported["documents"] += 1
            except Exception:
                pass
        for t in data.get("tasks", []):
            try:
                conn.execute("INSERT OR IGNORE INTO review_tasks (id, doc_id, filename, status, step, progress, reviewer, created_at) VALUES (?,?,?,?,?,?,?,?)",
                             (t["id"], t.get("doc_id"), t.get("filename", ""), t.get("status", "done"), t.get("step", "finish"), t.get("progress", 100), t.get("reviewer", "admin"), t.get("created_at", db.now())))
                imported["tasks"] += 1
            except Exception:
                pass
        for c in data.get("kb_chunks", []):
            try:
                conn.execute("INSERT OR IGNORE INTO kb_chunks (doc_id, doc_version, clause_no, chunk_text, page_no) VALUES (?,?,?,?,?)",
                             (c["doc_id"], c.get("doc_version", ""), c.get("clause_no", ""), c["chunk_text"], c.get("page_no", 0)))
                imported["kb_chunks"] += 1
            except Exception:
                pass
    db.log_op(None, "admin", "import", f"批量导入: {imported}")
    return jsonify({"ok": True, "imported": imported})


# ---------- 统计与日志 ----------
@admin_api.route("/stats", methods=["GET"])
def stats():
    with db.db_session() as conn:
        def cnt(tbl):
            r = conn.execute(f"SELECT COUNT(*) c FROM {tbl}").fetchone()
            return r["c"] if r else 0
        return jsonify({
            "ok": True,
            "stats": {
                "documents": cnt("documents"),
                "tasks": cnt("review_tasks"),
                "issues": cnt("review_items"),
                "kb_chunks": cnt("kb_chunks"),
                "users": cnt("users"),
                "qa_logs": cnt("qa_log"),
                "logs": cnt("op_logs"),
            },
        })


@admin_api.route("/logs", methods=["GET"])
def logs():
    return jsonify({"ok": True, "logs": db.list_logs()})
