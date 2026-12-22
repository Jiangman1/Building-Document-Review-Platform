# -*- coding: utf-8 -*-
"""
报告中心 + 后台管理（用户/备份/日志）综合页。
UI 对齐《后台管理页面预览.html》：统计卡片 / 表格 / tag / 操作日志（审计留痕）。
"""
import streamlit as st

from app import ui_client
from app.ui_theme import (
    card_title,
    html_table,
    page_head,
    stat_cards,
    tag,
)

_STATUS_TAG = {
    "done": ("成功", "green"),
    "running": ("进行中", "blue"),
    "pending": ("排队中", "gray"),
    "failed": ("失败", "red"),
}


def render_report_center():
    page_head("报告中心", "历史审查任务与结论汇总 · 导出接口 GET /api/report/export/{task_id}")

    r = ui_client.review_history()
    if not r.get("ok"):
        st.error(r.get("msg", "获取历史失败"))
        return
    tasks = r.get("tasks", [])
    if not tasks:
        st.info("暂无审查历史")
        return

    card_title("审查任务历史", extra=f"共 {len(tasks)} 个任务 · 展示最近 20 条")
    rows = []
    for t in tasks[:20]:
        label, kind = _STATUS_TAG.get(t["status"], (t["status"], "gray"))
        rows.append([
            f"<b>{t['filename']}</b>",
            tag(label, kind),
            f"{t['step']} · {t['progress']}%",
            t["created_at"],
        ])
    html_table(["文档", "状态", "进度", "创建时间"], rows, align_center_cols=(1, 2, 3))

    for t in tasks[:20]:
        with st.expander(f"📄 {t['filename']} — 任务 {t['id']}"):
            if st.button(f"查看结果 {t['id']}", key=f"res_{t['id']}"):
                rr = ui_client.review_result(t["id"])
                if rr.get("ok"):
                    items = rr["items"]
                    st.markdown(
                        f"共 {len(items)} 项：严重 {sum(1 for i in items if i['level'] == '严重')}、"
                        f"一般 {sum(1 for i in items if i['level'] == '一般')}、"
                        f"建议 {sum(1 for i in items if i['level'] == '建议')}"
                    )
                    for it in items[:10]:
                        st.markdown(f"- **{it['level']}** {it['clause_ref']}：{it['issue_desc'][:60]}")


def render_admin():
    page_head("后台管理", "数据 / 用户 / 权限全要素增删改查 · 政务级审计")

    tab_stats, tab_users, tab_backup, tab_logs = st.tabs(
        ["📈 系统统计", "👥 用户管理", "💾 数据管理", "📜 操作日志"]
    )

    # ---------- 系统统计 ----------
    with tab_stats:
        r = ui_client.admin_stats()
        if r.get("ok"):
            s = r["stats"]
            stat_cards([
                {"label": "文档总量", "value": s["documents"], "unit": "份"},
                {"label": "审查任务", "value": s["tasks"], "unit": "个"},
                {"label": "审查项", "value": s["issues"], "unit": "项", "gov": True},
                {"label": "知识分块", "value": s["kb_chunks"], "unit": "块"},
                {"label": "注册用户", "value": s["users"], "unit": "人"},
                {"label": "答疑次数", "value": s["qa_logs"], "unit": "次"},
            ])
        else:
            st.warning("后端未连接，请确认 Flask 已启动")

    # ---------- 用户管理 ----------
    with tab_users:
        r = ui_client.admin_users()
        if r.get("ok"):
            rows = []
            for u in r["users"]:
                role_kind = {"admin": "gray", "reviewer": "red", "user": "blue"}.get(
                    u["role"], "blue"
                )
                status_kind = "green" if u["status"] == "active" else "gray"
                rows.append([
                    f"U{u['id']:03d}",
                    f"<b>{u['username']}</b>",
                    u.get("display_name", "") or "—",
                    tag(u["role"], role_kind),
                    tag("启用" if u["status"] == "active" else "停用", status_kind),
                    u.get("last_login") or "—",
                ])
            card_title("用户管理")
            html_table(
                ["ID", "用户名", "姓名", "角色", "状态", "最近登录"],
                rows,
                align_center_cols=(3, 4),
            )
            for u in r["users"]:
                if u["username"] != "admin":
                    c = st.columns([4, 1])
                    c[0].caption(f"{u['username']} · {u.get('display_name', '')}")
                    if c[1].button("禁用/启用", key=f"u_{u['id']}"):
                        ui_client.admin_update_user(
                            u["username"],
                            status="disabled" if u["status"] == "active" else "active",
                        )
                        st.rerun()
        st.markdown("---")
        with st.expander("➕ 新建用户"):
            c1, c2, c3, c4, c5 = st.columns(5)
            uname = c1.text_input("用户名", key="nu")
            pwd = c2.text_input("密码", type="password", key="np")
            dname = c3.text_input("显示名", key="nd")
            role = c4.selectbox("角色", ["user", "reviewer", "admin"], key="nr")
            if c5.button("创建", use_container_width=True) and uname and pwd:
                rr = ui_client.admin_create_user(uname, pwd, dname, role)
                st.success("创建成功") if rr.get("ok") else st.error(rr.get("msg", "创建失败"))

    # ---------- 数据管理 ----------
    with tab_backup:
        card_title("数据库备份与恢复")
        c1, c2 = st.columns(2)
        if c1.button("🛡 立即备份", use_container_width=True):
            r = ui_client.admin_backup()
            st.success(f"备份完成：{r.get('name', '-')}") if r.get("ok") else st.error(
                r.get("msg", "备份失败")
            )
        if c2.button("📤 导出全量数据 JSON", use_container_width=True):
            st.info("导出接口：GET /api/admin/export（浏览器直接下载）")
        st.markdown("---")
        card_title("恢复备份", blue=True)
        st.warning("⚠️ 恢复操作将以备份内容覆盖当前数据库与知识库索引，恢复期间系统将停机维护。建议恢复前先执行一次全量备份。")
        restore_path = st.text_input("备份文件路径（服务器本地）", placeholder="data/backup_zhiyun_20260901.db")
        if st.button("⚠️ 恢复备份", use_container_width=True) and restore_path:
            r = ui_client.api("POST", "/api/admin/restore", json={"path": restore_path})
            st.success("恢复成功") if r.get("ok") else st.error(r.get("msg", "恢复失败"))

    # ---------- 操作日志 ----------
    with tab_logs:
        r = ui_client.admin_logs()
        if not r.get("ok"):
            st.warning("后端未连接")
            return
        card_title("操作日志（审计留痕）")
        rows = []
        for lg in r["logs"][:50]:
            rows.append([
                f"<span style='color:#9CA3AF;font-size:12px;white-space:nowrap;'>{lg['created_at']}</span>",
                lg["username"],
                tag(lg["action"], "blue"),
                lg["detail"],
            ])
        html_table(["时间", "操作人", "动作", "详情"], rows)
