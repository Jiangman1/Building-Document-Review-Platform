# -*- coding: utf-8 -*-
"""
智审云筑 - SQLite 数据访问层
================================
单文件轻量数据库，表结构覆盖：用户/角色/文档/审查任务/审查项/反馈/知识库分块/操作日志。
线程安全：Flask 多线程下每请求独立连接（check_same_thread=False + 连接池）。
"""
import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime

from app import config

# 全局写锁：SQLite 单写者模型，避免并发写冲突
_WRITE_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name  TEXT DEFAULT '',
    role          TEXT DEFAULT 'user',      -- user | reviewer | admin
    status        TEXT DEFAULT 'active',    -- active | disabled
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login    TIMESTAMP
);

CREATE TABLE IF NOT EXISTS roles (
    role        TEXT PRIMARY KEY,
    perm_review INTEGER DEFAULT 0,   -- 发起审查
    perm_kb     INTEGER DEFAULT 0,   -- 知识库管理
    perm_qa     INTEGER DEFAULT 0,   -- AI 答疑
    perm_report INTEGER DEFAULT 0,   -- 报告导出
    perm_admin  INTEGER DEFAULT 0,   -- 后台管理
    perm_backup INTEGER DEFAULT 0,   -- 数据备份恢复
    perm_user   INTEGER DEFAULT 0    -- 用户管理
);

CREATE TABLE IF NOT EXISTS documents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    filename   TEXT NOT NULL,
    file_type  TEXT NOT NULL,          -- pdf | docx | md | txt
    size_bytes INTEGER DEFAULT 0,
    uploader   TEXT DEFAULT 'admin',
    status     TEXT DEFAULT 'uploaded', -- uploaded | processing | done | failed
    task_id    TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS review_tasks (
    id         TEXT PRIMARY KEY,        -- task_id (uuid)
    doc_id     INTEGER,
    filename   TEXT,
    status     TEXT DEFAULT 'queued',   -- queued | running | done | failed
    step       TEXT DEFAULT 'init',     -- parse|chunk|retrieve|generate|finish
    progress   INTEGER DEFAULT 0,       -- 0-100
    total_issues INTEGER DEFAULT 0,
    result     TEXT,                    -- JSON 审查结果
    reviewer   TEXT DEFAULT 'admin',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS review_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    TEXT,
    issue_no   INTEGER,
    level      TEXT,                    -- 严重|一般|建议
    clause_ref TEXT,                    -- 引用条文
    issue_desc TEXT,                    -- 问题描述
    evidence   TEXT,                    -- 原文证据
    revision   TEXT,                    -- 修订建议
    mark       TEXT DEFAULT '?',        -- 四色: ✓ ! ? ⊘
    mark_note  TEXT DEFAULT '',
    confidence REAL DEFAULT 0.0,
    sources    TEXT,                    -- JSON 溯源
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feedback_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    TEXT,
    item_id    INTEGER,
    mark       TEXT,
    note       TEXT,
    reviewer   TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS kb_chunks (
    chunk_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      TEXT,                  -- 规范编号 如 GB50016-2018
    doc_version TEXT,                  -- 版本号
    clause_no   TEXT,                  -- 条文号 如 5.2.3
    chunk_text  TEXT,
    page_no     INTEGER DEFAULT 0,
    status      TEXT DEFAULT 'active', -- active | deprecated
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS kb_docs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id     TEXT UNIQUE,            -- GB50016-2018
    title      TEXT,
    version    TEXT,
    status     TEXT DEFAULT 'active',  -- active | deprecated
    clause_cnt INTEGER DEFAULT 0,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS qa_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    question   TEXT,
    answer     TEXT,
    sources    TEXT,
    provider   TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS op_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    username   TEXT,
    action     TEXT,                   -- login | upload | review | feedback | backup | restore | user_crud | kb_op | export
    detail     TEXT,
    ip         TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def get_conn():
    # timeout 让 sqlite 在遇到写锁时自动等待（默认 5s 太短，审查任务并发写入易报 readonly）
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    # 忙等重试：避免 WAL 模式下多线程争锁直接抛 "database is locked"
    conn.execute("PRAGMA busy_timeout=30000;")
    # journal_mode 是持久化设置，仅在不一致时才切换；每次连接都写会在并发下失败
    try:
        if (conn.execute("PRAGMA journal_mode;").fetchone()[0] or "").lower() != "wal":
            conn.execute("PRAGMA journal_mode=WAL;")
    except sqlite3.Error:
        pass  # 已有其他连接持有写锁时忽略，本连接仍可正常读写
    return conn


@contextmanager
def db_session():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db_session() as conn:
        conn.executescript(SCHEMA)
        _seed(conn)


def _seed(conn):
    """种子数据：默认角色权限 + 超级管理员。"""
    roles = [
        ("admin", 1, 1, 1, 1, 1, 1, 1),
        ("reviewer", 1, 0, 1, 1, 0, 0, 0),
        ("user", 1, 0, 1, 0, 0, 0, 0),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO roles (role, perm_review, perm_kb, perm_qa, perm_report, perm_admin, perm_backup, perm_user) VALUES (?,?,?,?,?,?,?,?)",
        roles,
    )
    # 默认 admin / admin123（SHA-256 明文哈希，生产环境替换为 bcrypt）
    import hashlib
    h = hashlib.sha256("admin123".encode()).hexdigest()
    conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, display_name, role) VALUES ('admin', ?, '系统管理员', 'admin')",
        (h,),
    )


# ================= 工具 =================

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def hash_pwd(pwd: str) -> str:
    import hashlib
    return hashlib.sha256(pwd.encode()).hexdigest()


def new_task_id() -> str:
    return uuid.uuid4().hex[:12]


# ================= 用户 =================

def create_user(username, password, display_name="", role="user"):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute(
            "INSERT INTO users (username, password_hash, display_name, role) VALUES (?,?,?,?)",
            (username, hash_pwd(password), display_name, role),
        )
        log_op(conn, username, "user_crud", f"创建用户 {username}")


def list_users():
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def get_user(username):
    with db_session() as conn:
        r = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return dict(r) if r else None


def update_user(username, **fields):
    allowed = {"display_name", "role", "status"}
    with _WRITE_LOCK, db_session() as conn:
        for k, v in fields.items():
            if k in allowed:
                conn.execute(f"UPDATE users SET {k}=? WHERE username=?", (v, username))
        log_op(conn, username, "user_crud", f"更新用户 {username}: {list(fields.keys())}")


def delete_user(username):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute("DELETE FROM users WHERE username=?", (username,))
        log_op(conn, "admin", "user_crud", f"删除用户 {username}")


def verify_login(username, password):
    u = get_user(username)
    if u and u["password_hash"] == hash_pwd(password) and u["status"] == "active":
        with _WRITE_LOCK, db_session() as conn:
            conn.execute("UPDATE users SET last_login=? WHERE username=?", (now(), username))
            log_op(conn, username, "login", "登录成功")
        return u
    return None


# ================= 权限 =================

def get_perms(role):
    with db_session() as conn:
        r = conn.execute("SELECT * FROM roles WHERE role=?", (role,)).fetchone()
        return dict(r) if r else {}


def list_roles():
    with db_session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM roles").fetchall()]


# ================= 文档 / 审查 =================

def insert_doc(filename, file_type, size_bytes, uploader="admin"):
    with _WRITE_LOCK, db_session() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, file_type, size_bytes, uploader) VALUES (?,?,?,?)",
            (filename, file_type, size_bytes, uploader),
        )
        return cur.lastrowid


def list_docs():
    with db_session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()]


def create_task(doc_id, filename, reviewer="admin"):
    tid = new_task_id()
    with _WRITE_LOCK, db_session() as conn:
        conn.execute(
            "INSERT INTO review_tasks (id, doc_id, filename, status, step, reviewer) VALUES (?,?,?,?,?,?)",
            (tid, doc_id, filename, "queued", "init", reviewer),
        )
        conn.execute("UPDATE documents SET status='processing', task_id=? WHERE id=?", (tid, doc_id))
        log_op(conn, reviewer, "review", f"发起审查任务 {tid} 文档 {filename}")
    return tid


def update_task(tid, **fields):
    allowed = {"status", "step", "progress", "total_issues", "result", "finished_at"}
    with _WRITE_LOCK, db_session() as conn:
        for k, v in fields.items():
            if k in allowed and v is not None:
                conn.execute(f"UPDATE review_tasks SET {k}=? WHERE id=?", (v, tid))
        if fields.get("status") == "done":
            conn.execute("UPDATE documents SET status='done' WHERE task_id=?", (tid,))


def get_task(tid):
    with db_session() as conn:
        r = conn.execute("SELECT * FROM review_tasks WHERE id=?", (tid,)).fetchone()
        return dict(r) if r else None


def list_tasks(limit=50):
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM review_tasks ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def clear_items(tid):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute("DELETE FROM review_items WHERE task_id=?", (tid,))


def insert_items(tid, items):
    with _WRITE_LOCK, db_session() as conn:
        for it in items:
            conn.execute(
                """INSERT INTO review_items
                   (task_id, issue_no, level, clause_ref, issue_desc, evidence, revision, mark, confidence, sources)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (tid, it["issue_no"], it.get("level", "一般"), it.get("clause_ref", ""),
                 it.get("issue_desc", ""), it.get("evidence", ""), it.get("revision", ""),
                 it.get("mark", "?"), it.get("confidence", 0.0),
                 json.dumps(it.get("sources", []), ensure_ascii=False)),
            )


def get_items(tid):
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM review_items WHERE task_id=? ORDER BY issue_no", (tid,)).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["sources"] = json.loads(d["sources"] or "[]")
            items.append(d)
        return items


def submit_feedback(tid, item_id, mark, note, reviewer):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute(
            "UPDATE review_items SET mark=?, mark_note=? WHERE id=?",
            (mark, note, item_id),
        )
        conn.execute(
            "INSERT INTO feedback_log (task_id, item_id, mark, note, reviewer) VALUES (?,?,?,?,?)",
            (tid, item_id, mark, note, reviewer),
        )
        log_op(conn, reviewer, "feedback", f"复核项 {item_id} 标记 {mark}")


# ================= 知识库 =================

def upsert_kb_doc(doc_id, title, version, clause_cnt=0):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute(
            """INSERT INTO kb_docs (doc_id, title, version, clause_cnt) VALUES (?,?,?,?)
               ON CONFLICT(doc_id) DO UPDATE SET title=excluded.title, version=excluded.version, clause_cnt=excluded.clause_cnt""",
            (doc_id, title, version, clause_cnt),
        )


def list_kb_docs():
    with db_session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM kb_docs ORDER BY doc_id").fetchall()]


def set_kb_doc_status(doc_id, status):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute("UPDATE kb_docs SET status=? WHERE doc_id=?", (status, doc_id))
        conn.execute("UPDATE kb_chunks SET status=? WHERE doc_id=?", (status, doc_id))
        log_op(conn, "admin", "kb_op", f"规范 {doc_id} 状态置为 {status}")


def delete_kb_doc(doc_id):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute("DELETE FROM kb_chunks WHERE doc_id=?", (doc_id,))
        conn.execute("DELETE FROM kb_docs WHERE doc_id=?", (doc_id,))
        log_op(conn, "admin", "kb_op", f"删除规范 {doc_id}")


def count_kb_chunks():
    with db_session() as conn:
        r = conn.execute("SELECT COUNT(*) c FROM kb_chunks WHERE status='active'").fetchone()
        return r["c"] if r else 0


def insert_kb_chunks(chunks):
    """chunks: list of dict(doc_id, doc_version, clause_no, chunk_text, page_no)"""
    with _WRITE_LOCK, db_session() as conn:
        conn.executemany(
            """INSERT INTO kb_chunks (doc_id, doc_version, clause_no, chunk_text, page_no) VALUES (?,?,?,?,?)""",
            [(c["doc_id"], c.get("doc_version", ""), c.get("clause_no", ""), c["chunk_text"], c.get("page_no", 0)) for c in chunks],
        )


def query_kb_chunks(doc_id=None, status="active"):
    with db_session() as conn:
        if doc_id:
            rows = conn.execute("SELECT * FROM kb_chunks WHERE doc_id=? AND status=?", (doc_id, status)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM kb_chunks WHERE status=?", (status,)).fetchall()
        return [dict(r) for r in rows]


# ================= 答疑日志 =================

def log_qa(question, answer, sources, provider):
    with _WRITE_LOCK, db_session() as conn:
        conn.execute(
            "INSERT INTO qa_log (question, answer, sources, provider) VALUES (?,?,?,?)",
            (question, answer, json.dumps(sources, ensure_ascii=False), provider),
        )


# ================= 操作日志 / 备份 =================

def log_op(conn_or_none, username, action, detail, ip=""):
    try:
        if conn_or_none is None:
            with db_session() as conn:
                conn.execute("INSERT INTO op_logs (username, action, detail, ip) VALUES (?,?,?,?)",
                             (username, action, detail, ip))
        else:
            conn_or_none.execute("INSERT INTO op_logs (username, action, detail, ip) VALUES (?,?,?,?)",
                                 (username, action, detail, ip))
    except Exception:
        pass  # 日志失败不影响主流程


def list_logs(limit=200):
    with db_session() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM op_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]


def backup_db(target_path=None):
    """SQLite 在线备份（VACUUM INTO 语义，WAL 模式下安全）。"""
    import shutil
    from pathlib import Path
    target = Path(target_path) if target_path else config.DATA_DIR / f"backup_zhiyun_{time.strftime('%Y%m%d_%H%M%S')}.db"
    target.parent.mkdir(parents=True, exist_ok=True)
    with db_session() as conn:
        conn.execute("VACUUM INTO ?", (str(target),))
    log_op(None, "admin", "backup", f"数据库备份至 {target.name}")
    return str(target)


def restore_db(source_path):
    """从备份文件恢复：关闭现有连接后原子替换。"""
    import os
    from pathlib import Path
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"备份文件不存在: {src}")
    db_path = Path(config.DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".db.restore")
    with _WRITE_LOCK:
        # 复制备份为恢复文件，再原子替换（Windows 下先删旧）
        shutil_copy = __import__("shutil").copy2
        shutil_copy(str(src), str(tmp))
        if db_path.exists():
            os.remove(db_path)
        os.replace(tmp, db_path)
        # WAL/SHM 残留清理
        for suffix in (".db-wal", ".db-shm"):
            p = Path(str(db_path) + suffix)
            if p.exists():
                try:
                    os.remove(p)
                except OSError:
                    pass
    log_op(None, "admin", "restore", f"从 {src.name} 恢复数据库")
    init_db()
    return True
