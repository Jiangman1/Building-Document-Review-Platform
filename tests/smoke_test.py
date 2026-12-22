# -*- coding: utf-8 -*-
"""
智审云筑 - 端到端冒烟测试
===========================
覆盖：登录 → 知识库检索 → 文档上传 → 发起审查 → 进度轮询 → 结果获取 → 四色反馈 → AI 答疑。
用法：venv/Scripts/python.exe tests/smoke_test.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests

BASE = "http://127.0.0.1:5000"
SAMPLE = Path(__file__).parent.parent / "data" / "raw_docs" / "样例_地下室防水施工方案.txt"

PASS, FAIL = 0, 0


def check(name, cond, extra=""):
    global PASS, FAIL
    mark = "✅" if cond else "❌"
    if cond:
        PASS += 1
    else:
        FAIL += 1
    print(f"  {mark} {name} {extra}")
    return cond


def main():
    print("=" * 56)
    print("智审云筑 端到端冒烟测试")
    print("=" * 56)

    # 1) 健康检查
    print("\n[1] 健康检查")
    r = requests.get(f"{BASE}/api/health", timeout=10)
    j = r.json()
    check("GET /api/health", r.status_code == 200 and j.get("ok"),
          f"(provider={j.get('llm_provider')}, chunks={j.get('kb_chunks')})")

    # 2) 登录
    print("\n[2] 登录")
    r = requests.post(f"{BASE}/api/admin/login", json={"username": "admin", "password": "admin123"}, timeout=10)
    j = r.json()
    check("POST /api/admin/login", r.status_code == 200 and j.get("ok"),
          f"(role={j.get('user', {}).get('role')})")

    # 3) 知识库检索
    print("\n[3] 知识库 GKGR 检索")
    r = requests.get(f"{BASE}/api/kb/search", params={"text": "基坑防护栏杆"}, timeout=30)
    j = r.json()
    hits = j.get("hits", [])
    check("GET /api/kb/search", j.get("ok") and len(hits) > 0, f"(命中 {len(hits)} 条)")
    if hits:
        check("检索命中 JGJ59", any("jgj59" in str(h.get("doc_id", "")).lower() for h in hits))

    # 4) 上传样例文档
    print("\n[4] 上传样例文档")
    with open(SAMPLE, "rb") as f:
        r = requests.post(f"{BASE}/api/review/upload", files={"file": (SAMPLE.name, f, "text/plain")}, timeout=30)
    j = r.json()
    check("POST /api/review/upload", r.status_code == 200 and j.get("ok"),
          f"(doc_id={j.get('doc_id')})")
    doc_id = j.get("doc_id")

    # 5) 发起审查
    print("\n[5] 发起审查任务")
    r = requests.post(f"{BASE}/api/review/start", json={"doc_id": doc_id}, timeout=30)
    j = r.json()
    check("POST /api/review/start", j.get("ok"), f"(task_id={j.get('task_id')})")
    task_id = j.get("task_id")

    # 6) 轮询进度
    print("\n[6] 进度轮询")
    done = False
    for _ in range(60):
        r = requests.get(f"{BASE}/api/review/status/{task_id}", timeout=10)
        j = r.json()
        t = j.get("task", {})
        if t.get("status") in ("done", "failed"):
            done = t.get("status") == "done"
            break
        time.sleep(1)
    check("审查任务完成", done, f"(最终状态={t.get('status')}, 步骤={t.get('step')})")

    # 7) 获取结果
    print("\n[7] 审查结果")
    r = requests.get(f"{BASE}/api/review/result/{task_id}", timeout=10)
    j = r.json()
    items = j.get("items", [])
    check("GET /api/review/result", j.get("ok") and items is not None,
          f"(审查项 {len(items)} 条)")
    if items:
        first = items[0]
        check("审查项含条文引用", bool(first.get("clause_ref")), f"(如 {first.get('clause_ref')})")
        check("审查项含溯源", bool(first.get("sources")))

    # 8) 四色反馈
    print("\n[8] 四色复核反馈")
    if items:
        r = requests.post(f"{BASE}/api/review/feedback",
                          json={"task_id": task_id, "item_id": items[0]["id"], "mark": "⊘", "note": "测试驳回"},
                          headers={"X-Username": "admin"}, timeout=10)
        j = r.json()
        check("POST /api/review/feedback(⊘)", j.get("ok"))
        # 验证 golden_set 回流
        from app import config
        gs = Path(config.GOLDEN_SET_PATH)
        check("误报样本回流 golden_set", gs.exists() and "false_positive" in gs.read_text(encoding="utf-8"))

    # 9) AI 答疑
    print("\n[9] AI 答疑（RAG 溯源）")
    r = requests.post(f"{BASE}/api/qa/ask", json={"question": "冬季施工混凝土养护有什么要求？"}, timeout=60)
    j = r.json()
    check("POST /api/qa/ask", j.get("ok") and bool(j.get("answer")),
          f"(provider={j.get('provider')}, 溯源 {len(j.get('sources', []))} 条)")

    # 10) 后台管理
    print("\n[10] 后台管理")
    r = requests.get(f"{BASE}/api/admin/stats", timeout=10)
    j = r.json()
    check("GET /api/admin/stats", j.get("ok"), f"(stats={j.get('stats')})")
    r = requests.get(f"{BASE}/api/admin/backup", timeout=30)
    j = r.json()
    check("GET /api/admin/backup", j.get("ok"), f"(备份={j.get('name', '')})")
    r = requests.get(f"{BASE}/api/admin/users", timeout=10)
    j = r.json()
    check("GET /api/admin/users", j.get("ok"), f"(用户 {len(j.get('users', []))} 个)")
    r = requests.get(f"{BASE}/api/admin/roles", timeout=10)
    j = r.json()
    check("GET /api/admin/roles", j.get("ok"), f"(角色 {len(j.get('roles', []))} 个)")

    print("=" * 56)
    print(f"冒烟测试结果：✅ {PASS} 项通过 / ❌ {FAIL} 项失败")
    print("=" * 56)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
