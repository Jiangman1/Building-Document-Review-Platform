# -*- coding: utf-8 -*-
"""
智审云筑 - Streamlit 前端入口
===============================
启动：python -m streamlit run app/ui.py --server.port 18501
UI 设计严格对齐《前端页面预览.html》《后台管理页面预览.html》模板。
"""
import streamlit as st

from app import ui_client
from app.ui_pages import kb_manager, qa_assistant, report_center, review_workbench
from app.ui_theme import ACCENT, GOV, PRIMARY, footer_note, inject_css, nav_bar, page_head, topbar


# 页面名映射（sidebar / topbar 统一）
_PAGE_MAP = {
    "工作台": "review_workbench",
    "审查任务": "review_workbench",
    "知识库": "kb_manager",
    "AI答疑": "qa_assistant",
    "报告中心": "report_center",
    "后台管理": "admin",
}
_DEFAULT_PAGE = "工作台"


def _ensure_page_state():
    """从 session state 获取当前页面。"""
    if "page" not in st.session_state:
        st.session_state.page = _DEFAULT_PAGE

# ---------------- 页面级配置 ----------------
st.set_page_config(
    page_title="智审云筑 - 建筑文档RAG智能审查系统",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- 全局样式（模板级） ----------------
inject_css()

_ROLE_CN = {"admin": "系统管理员", "reviewer": "项目总工", "user": "普通工程师"}
_ROLE_FULL = {"admin": "系统管理员", "reviewer": "项目总工/审图师", "user": "普通工程师"}


# ---------------- 登录页（模板卡片风格） ----------------
def login_view():
    topbar(active="", user_text="未登录")
    page_head("系统登录", "政务级身份认证 · RBAC 权限体系")
    _, c2, _ = st.columns([1.3, 1, 1.3])
    with c2:
        st.markdown(
            f"<div style='background:#fff;border-radius:12px;padding:22px 26px 6px;"
            f"box-shadow:0 1px 3px rgba(0,0,0,.06);border-top:4px solid {PRIMARY};'>"
            f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:14px;'>"
            f"<div style='width:38px;height:38px;background:{GOV};border-radius:8px;display:flex;"
            f"align-items:center;justify-content:center;font-size:20px;font-weight:bold;color:#fff;'>筑</div>"
            f"<div><div style='font-size:17px;font-weight:600;color:#111827;'>智审云筑</div>"
            f"<div style='font-size:11px;color:#6B7280;'>建筑文档RAG智能审查系统 · V1.0</div></div>"
            f"</div></div>",
            unsafe_allow_html=True,
        )
        username = st.text_input("用户名", value="admin")
        password = st.text_input("密码", type="password", value="admin123")
        if st.button("🔐 登 录", type="primary", use_container_width=True):
            r = ui_client.admin_login(username, password)
            if r.get("ok"):
                st.session_state["login"] = r["user"]
                st.session_state["perms"] = r.get("perms", {})
                st.rerun()
            else:
                st.error("登录失败，请检查后端服务是否启动、账号密码是否正确")
        st.caption("默认账号 admin / admin123（首次使用请修改） · 登录后权限按 RBAC 角色矩阵分配")


# ---------------- 侧边栏（模板 .sidebar） ----------------
def render_sidebar(user):
    display = user.get("display_name") or user["username"]
    role = user.get("role", "user")
    role_text = _ROLE_FULL.get(role, role)
    # 避免昵称与角色重复显示（如 display_name=系统管理员 + admin）
    sub_text = "" if display == role_text else role_text
    st.markdown(
        f"<div style='padding:14px 16px 10px;border-bottom:1px solid #E5E7EB;margin-bottom:10px;'>"
        f"<div style='display:flex;align-items:center;gap:10px;'>"
        f"<div style='width:32px;height:32px;border-radius:50%;background:{ACCENT};color:#8B5E00;"
        f"display:flex;align-items:center;justify-content:center;font-weight:bold;'>{(display or '客')[0]}</div>"
        f"<div><div style='font-size:14px;font-weight:600;color:#111827;'>{display}</div>"
        f"<div style='font-size:11px;color:#6B7280;'>{sub_text}</div></div>"
        f"</div></div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div style='font-size:11px;color:#9CA3AF;padding:6px 6px 2px;letter-spacing:1px;'>功能导航</div>",
        unsafe_allow_html=True,
    )

    # 侧边栏选项与顶部导航统一
    options = ["📋 审查工作台", "📚 知识库管理", "🤖 AI 答疑助手", "📊 报告中心", "🛠 后台管理"]
    page_to_label = {
        "工作台": "📋 审查工作台",
        "审查任务": "📋 审查工作台",
        "知识库": "📚 知识库管理",
        "AI答疑": "🤖 AI 答疑助手",
        "报告中心": "📊 报告中心",
        "后台管理": "🛠 后台管理",
    }
    # 一个侧栏项可能对应多个页面别名（如 工作台/审查任务 同为审查工作台）。
    # 若用 {v: k} 直接反转，重复 value 会被后者覆盖（工作台 -> 审查任务），
    # 导致每次 rerun 侧边栏把顶部导航选中的 page 强行改回去（导航"点了没反应"的根因）。
    label_to_pages = {}
    for _p, _l in page_to_label.items():
        label_to_pages.setdefault(_l, []).append(_p)

    current_label = page_to_label.get(st.session_state.page, options[0])
    # 关键：顶部导航切换 page 后，强制同步 radio 的 widget 状态，
    # 否则 radio 旧值会在本次 rerun 中把 page 改回去（导航"点了没反应"的根因）
    if st.session_state.get("sidebar_nav") != current_label:
        st.session_state["sidebar_nav"] = current_label
    idx = options.index(current_label)

    selected_label = st.radio(
        "功能导航",
        options,
        index=idx,
        label_visibility="collapsed",
        key="sidebar_nav",
    )
    # 别名保护：当前 page 已属于该侧栏项时保持现状，避免覆盖顶部导航的选择
    candidates = label_to_pages.get(selected_label, [_DEFAULT_PAGE])
    selected_page = st.session_state.page if st.session_state.page in candidates else candidates[0]
    if selected_page != st.session_state.page:
        st.session_state.page = selected_page
        st.rerun()

    st.markdown("---")
    if st.button("🚪 退出登录", use_container_width=True):
        st.session_state.pop("login", None)
        st.session_state.pop("perms", None)
        st.session_state.pop("page", None)
        st.rerun()
    st.caption("智审云筑 v1.0 · Flask + Streamlit + SQLite")
    return selected_page


# ---------------- 主界面 ----------------
def main_view():
    _ensure_page_state()
    user = st.session_state["login"]
    display = user.get("display_name") or user["username"]
    role_cn = _ROLE_CN.get(user.get("role", "user"), "用户")
    # 避免 display_name 与角色名重复（如 display_name=系统管理员 + admin）
    user_text = display if display == role_cn else f"{display} · {role_cn}"

    with st.sidebar:
        render_sidebar(user)

    page = st.session_state.page
    gov_mode = page == "后台管理"
    topbar(active=page, user_text=user_text, gov_mode=gov_mode)
    nav_bar(active=page)

    if page in ("工作台", "审查任务"):
        review_workbench.render()
    elif page == "知识库":
        kb_manager.render()
    elif page == "AI答疑":
        qa_assistant.render()
    elif page == "报告中心":
        report_center.render_report_center()
    elif page == "后台管理":
        # 后台管理仅 admin/reviewer 可进入（RBAC 前端软控制）
        if user.get("role", "user") not in ("admin", "reviewer"):
            st.error("当前角色无后台管理权限")
        else:
            report_center.render_admin()
    else:
        review_workbench.render()

    footer_note()


if "login" not in st.session_state:
    login_view()
else:
    main_view()
