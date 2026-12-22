# -*- coding: utf-8 -*-
"""端到端冒烟测试：健康检查 -> 上传 -> 发起审查 -> 轮询 -> 取结果"""
import io
import json
import time
from pathlib import Path

import app.server as S

c = S.app.test_client()

print("=" * 60)
print("1) 健康检查")
r = c.get("/api/health")
print("   status:", r.status_code)
print("   body:", json.dumps(r.get_json(), ensure_ascii=False))
assert r.status_code == 200, "健康检查失败"

print("=" * 60)
print("2) 上传待审文档")
src = Path("data/raw_docs/样例_地下室防水施工方案.txt")
print("   源文件:", src, "存在:", src.exists())
with open(src, "rb") as fh:
    data = {"file": (io.BytesIO(fh.read()), src.name)}
    r = c.post("/api/review/upload", data=data, content_type="multipart/form-data")
print("   status:", r.status_code)
print("   body:", json.dumps(r.get_json(), ensure_ascii=False))
assert r.status_code == 200, "上传失败"
doc_id = r.get_json()["doc_id"]

print("=" * 60)
print("3) 发起审查任务")
r = c.post("/api/review/start", json={"doc_id": doc_id})
print("   status:", r.status_code)
print("   body:", json.dumps(r.get_json(), ensure_ascii=False))
assert r.status_code == 200, "启动审查失败"
tid = r.get_json()["task_id"]

print("=" * 60)
print("4) 轮询任务状态")
final = None
for i in range(120):
    r = c.get(f"/api/review/status/{tid}")
    st = (r.get_json() or {}).get("task") or {}
    st = {"status": st.get("status"), "msg": st.get("stage") or st.get("error") or ""}
    if i % 5 == 0:
        print(f"   [{i * 2}s] status={st.get('status')} msg={st.get('msg', '')}")
    if st.get("status") in ("done", "success", "completed", "failed", "error"):
        final = st
        break
    time.sleep(2)
print("   最终:", json.dumps(final, ensure_ascii=False)[:400])

print("=" * 60)
print("5) 获取审查结果")
r = c.get(f"/api/review/result/{tid}")
res = r.get_json()
print("   status:", r.status_code)
if res and res.get("ok"):
    items = res.get("data", {}).get("items") or res.get("items") or []
    print(f"   问题条目数: {len(items)}")
    for it in items[:3]:
        print("   -", json.dumps(it, ensure_ascii=False)[:220])
else:
    print("   body:", json.dumps(res, ensure_ascii=False)[:400])

print("=" * 60)
print("测试结束")
