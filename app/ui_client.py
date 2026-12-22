# -*- coding: utf-8 -*-
"""Streamlit 前端 API 客户端（统一封装 Flask 调用）。"""
import os

import requests

API_BASE = os.getenv("ZY_API_BASE", "http://127.0.0.1:5000")


def api(method, path, **kwargs):
    url = f"{API_BASE}{path}"
    kwargs.setdefault("timeout", 300)
    try:
        resp = requests.request(method, url, **kwargs)
    except requests.exceptions.ConnectionError as exc:
        return {"ok": False, "msg": f"无法连接到后端服务 {API_BASE}，请确认 Flask 已启动。",
                "_connection_error": True, "_exception": str(exc)}
    except requests.exceptions.Timeout as exc:
        return {"ok": False, "msg": f"后端请求超时：{exc}"}
    except Exception as exc:
        return {"ok": False, "msg": f"后端请求异常：{exc}"}
    try:
        return resp.json()
    except Exception:
        return {"ok": False, "msg": f"HTTP {resp.status_code}"}


# ---------- 审查 ----------
def upload_file(file_obj):
    return api("POST", "/api/review/upload", files={"file": file_obj})


def start_review(doc_id):
    return api("POST", "/api/review/start", json={"doc_id": doc_id})


def review_status(task_id):
    return api("GET", f"/api/review/status/{task_id}")


def review_result(task_id):
    return api("GET", f"/api/review/result/{task_id}")


def submit_feedback(task_id, item_id, mark, note=""):
    return api("POST", "/api/review/feedback",
               json={"task_id": task_id, "item_id": item_id, "mark": mark, "note": note},
               headers={"X-Username": "admin"})


def review_history():
    return api("GET", "/api/review/history")


# ---------- 知识库 ----------
def kb_list():
    return api("GET", "/api/kb/list")


def kb_search(text):
    return api("GET", "/api/kb/search", params={"text": text})


def kb_upload(doc_id, version, title, file_bytes, filename):
    return api("POST", "/api/kb/upload",
               data={"doc_id": doc_id, "version": version, "title": title},
               files={"file": (filename, file_bytes, "text/plain")})


def kb_set_status(doc_id, status):
    return api("POST", "/api/kb/status", json={"doc_id": doc_id, "status": status})


def kb_delete(doc_id):
    return api("DELETE", f"/api/kb/doc/{doc_id}")


# ---------- 答疑 ----------
def qa_ask(question):
    return api("POST", "/api/qa/ask", json={"question": question})


# ---------- 后台 ----------
def admin_login(username, password):
    return api("POST", "/api/admin/login", json={"username": username, "password": password})


def admin_stats():
    return api("GET", "/api/admin/stats")


def admin_users():
    return api("GET", "/api/admin/users")


def admin_create_user(username, password, display_name, role):
    return api("POST", "/api/admin/users",
               json={"username": username, "password": password,
                     "display_name": display_name, "role": role})


def admin_update_user(username, **fields):
    return api("PUT", f"/api/admin/users/{username}", json=fields)


def admin_delete_user(username):
    return api("DELETE", f"/api/admin/users/{username}")


def admin_roles():
    return api("GET", "/api/admin/roles")


def admin_backup():
    return api("GET", "/api/admin/backup")


def admin_logs():
    return api("GET", "/api/admin/logs")
