# -*- coding: utf-8 -*-
"""
智审云筑 UI 主题模块
====================
严格对齐设计模板《前端页面预览.html》《后台管理页面预览.html》：
- 科技蓝 #1A56DB + 政务红 #C62828 双色渐变顶栏（含"筑"徽标）
- 白底侧栏（活动项左侧 3px 色条 + 浅色底）
- 卡片 h3 左侧 4px 色条（蓝=业务 / 红=政务）
- stat 统计卡左侧 4px 色条
- 表头浅蓝底 / 红头浅红底、tag 四色标签、btn 按钮体系
"""
import streamlit as st

# ---------------- 设计令牌（与模板一一对应） ----------------
PRIMARY = "#1A56DB"        # 科技蓝
PRIMARY_DARK = "#1648B8"
PRIMARY_DEEP = "#0F3D99"
GOV = "#C62828"            # 政务红
GOV_DARK = "#A71E1E"
ACCENT = "#FFD54F"         # 顶栏活动下划线黄
OK_GREEN = "#16A34A"
WARN_ORANGE = "#D97706"
BG = "#F5F7FA"
TEXT = "#1F2937"
MUTED = "#6B7280"
BORDER = "#E5E7EB"
BLUE_BG = "#F0F5FF"
BLUE_BORDER = "#C7D9F5"
RED_BG = "#FDECEC"
RED_BORDER = "#F5C6C6"
GREEN_BG = "#EAF7EE"
GREEN_BORDER = "#BFE3CC"
GRAY_BG = "#F3F4F6"

_NAV_ITEMS = [
    ("工作台", "review"),
    ("审查任务", "review"),
    ("知识库", "kb"),
    ("AI答疑", "qa"),
    ("报告中心", "report"),
    ("后台管理", "admin"),
]


# ---------------- 全局 CSS ----------------
def inject_css():
    """注入模板级全局样式：侧栏、按钮、表格、标签页、指标卡、进度条、聊天输入。"""
    st.markdown(f"""
    <style>
    /* ===== 全局底色与默认文字色（避免系统暗黑主题下白字看不清） ===== */
    .stApp {{ background: {BG}; }}
    .stMarkdown p, .stMarkdown li, .stMarkdown td, .stMarkdown th {{ color: {TEXT}; }}
    #MainMenu, header[data-testid="stHeader"], footer {{ visibility: hidden; }}
    section[data-testid="stSidebar"] > div:first-of-type {{ padding-top: 0 !important; }}

    /* ===== 侧栏：白底 + 模板 item 样式 ===== */
    [data-testid="stSidebar"] {{
        background: #FFFFFF !important;
        border-right: 1px solid {BORDER};
    }}
    [data-testid="stSidebar"] * {{ color: #4B5563; }}
    [data-testid="stSidebar"] .sidebar-logo {{ color: #fff; }}
    [data-testid="stSidebar"] hr {{ border-color: {BORDER}; }}
    [data-testid="stSidebar"] .stRadio > label,
    [data-testid="stSidebar"] [role="radiogroup"] > label {{ display: none; }}
    [data-testid="stSidebar"] [role="radiogroup"] {{ gap: 2px; }}
    [data-testid="stSidebar"] label[data-testid="stWidgetLabel"] {{ visibility: hidden; height: 0; }}

    /* 侧栏菜单项：模板 .item（hover 浅蓝 / active 左色条） */
    [data-testid="stSidebar"] [role="radio"] {{
        border-left: 3px solid transparent;
        border-radius: 0;
        padding: 11px 16px;
        background: transparent;
    }}
    [data-testid="stSidebar"] [role="radio"]:hover {{
        background: {BLUE_BG};
        color: {PRIMARY};
        border-left-color: {BLUE_BORDER};
    }}
    [data-testid="stSidebar"] [role="radio"][aria-checked="true"],
    [data-testid="stSidebar"] [role="radio"]:checked {{
        background: #EBF2FF;
        color: {PRIMARY};
        border-left-color: {PRIMARY};
        font-weight: 600;
    }}
    [data-testid="stSidebar"] [role="radio"][aria-checked="true"] p,
    [data-testid="stSidebar"] [role="radio"]:checked p {{
        color: {PRIMARY};
        font-weight: 600;
    }}

    /* ===== 按钮：模板 .btn 体系 ===== */
    .stButton > button {{
        border-radius: 6px;
        border: 1px solid {BLUE_BORDER};
        background: #fff;
        color: {PRIMARY};
        font-size: 13px;
        padding: 6px 18px;
        transition: all .15s;
    }}
    .stButton > button:hover {{
        background: {BLUE_BG};
        border-color: {PRIMARY};
        color: {PRIMARY};
    }}
    .stButton > button[kind="primary"] {{
        background: {PRIMARY};
        border-color: {PRIMARY};
        color: #fff;
    }}
    .stButton > button[kind="primary"]:hover {{
        background: {PRIMARY_DARK};
        border-color: {PRIMARY_DARK};
        color: #fff;
    }}

    /* ===== 标签页：模板 .tab（活动项底部 3px 色条） ===== */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 6px;
        border-bottom: 2px solid {BORDER};
    }}
    .stTabs [data-baseweb="tab"] {{
        background: transparent;
        border-radius: 8px 8px 0 0;
        padding: 8px 18px;
        font-size: 14px;
        color: {MUTED};
    }}
    .stTabs [data-baseweb="tab"]:hover {{ background: {BLUE_BG}; }}
    .stTabs [aria-selected="true"] {{
        background: #FFF9F9 !important;
        color: {GOV} !important;
        font-weight: 600;
    }}
    .stTabs [data-baseweb="tab-highlight"] {{ background: {GOV}; height: 3px; }}

    /* ===== 指标卡：模板 .stat（左侧 4px 色条） ===== */
    [data-testid="stMetric"] {{
        background: #fff;
        border: 1px solid #E3E9F5;
        border-radius: 10px;
        padding: 14px 16px 10px 18px;
        box-shadow: 0 1px 3px rgba(0,0,0,.06);
        position: relative;
        overflow: hidden;
    }}
    [data-testid="stMetric"]::before {{
        content: "";
        position: absolute;
        left: 0; top: 0; bottom: 0;
        width: 4px;
        background: {PRIMARY};
    }}
    [data-testid="stMetricGov"]::before {{ background: {GOV}; }}
    [data-testid="stMetricValue"] {{ color: {PRIMARY}; font-weight: 700; }}
    [data-testid="stMetricLabel"] p {{ color: {MUTED}; font-size: 12px; }}
    [data-testid="stMetricDelta"] > div {{ font-size: 11px; }}

    /* ===== 输入控件（白底深字，禁止暗色主题黑底） ===== */
    .stTextInput input, .stTextArea textarea, .stSelectbox > div > div,
    .stMultiselect > div > div, .stNumberInput input {{
        border: 1px solid #D1D5DB !important;
        border-radius: 6px !important;
        font-size: 13px;
        background: #FFFFFF !important;
        color: {TEXT} !important;
        -webkit-text-fill-color: {TEXT} !important;
    }}
    .stTextInput input::placeholder, .stTextArea textarea::placeholder {{
        color: #9CA3AF !important;
        -webkit-text-fill-color: #9CA3AF !important;
    }}
    .stTextInput input:focus, .stTextArea textarea:focus {{
        border-color: {PRIMARY} !important;
        box-shadow: 0 0 0 2px rgba(26,86,219,.12);
        background: #FFFFFF !important;
    }}
    .stTextArea > div > div {{
        background: #FFFFFF !important;
    }}
    [data-baseweb="select"] > div,
    [data-baseweb="select"] input {{
        background: #FFFFFF !important;
        color: {TEXT} !important;
    }}
    [data-baseweb="popover"] div {{
        color: {TEXT};
    }}

    /* ===== 进度条 ===== */
    .stProgress > div > div {{
        background: linear-gradient(90deg, {PRIMARY}, #4F83F1);
        border-radius: 5px;
    }}

    /* ===== 聊天输入：模板问答框样式（白底深字） ===== */
    .stChatInput textarea, [data-testid="stChatInput"] textarea {{
        border: 1px solid {BLUE_BORDER} !important;
        border-radius: 8px !important;
        background: #FFFFFF !important;
        color: {TEXT} !important;
        -webkit-text-fill-color: {TEXT} !important;
    }}
    .stChatInput textarea::placeholder, [data-testid="stChatInput"] textarea::placeholder {{
        color: #9CA3AF !important;
        -webkit-text-fill-color: #9CA3AF !important;
    }}
    [data-testid="stChatInput"] {{
        background: transparent !important;
    }}

    /* ===== 卡片容器（st.container(border=True)） ===== */
    [data-testid="stVerticalBlock"] {{ gap: 0.7rem; }}
    .stSidebar .stRadio div[role="radiogroup"] label {{ margin: 0; }}

    /* ===== 页面滚动容器内让顶栏吸附 ===== */
    .zy-topbar {{ position: sticky; top: 0; z-index: 100; }}
    </style>
    """, unsafe_allow_html=True)


# ---------------- 顶栏（模板 .topbar） ----------------
def topbar(active: str = "", user_text: str = "未登录", gov_mode: bool = False):
    """渲染红蓝双色渐变顶栏。active: 当前导航名（高亮）；gov_mode: 红色为主（后台）。

    顶部导航由 `nav_bar()` 使用原生 Streamlit button 渲染，避免 HTML 链接刷新页面导致
    session_state 丢失。顶栏本身只保留品牌区、标题区和用户胶囊。
    """
    badge_color = GOV if gov_mode else PRIMARY
    sys_name = "智审云筑 · 后台管理" if gov_mode else "智审云筑"
    sys_sub = "建筑文档RAG智能审查系统 · Admin Console" if gov_mode else "建筑文档RAG智能审查系统 · V1.0"
    avatar_char = (user_text or "客")[0]
    st.markdown(f"""
    <div class="zy-topbar" style="height:64px;background:linear-gradient(90deg,{GOV} 0%,{GOV} 18%,{PRIMARY} 18%,{PRIMARY} 100%);
         display:flex;align-items:center;padding:0 24px;box-shadow:0 2px 8px rgba(0,0,0,.15);margin:-1.2rem -1.2rem 0;border-radius:0;">
      <div style="display:flex;align-items:center;gap:10px;">
        <div style="width:38px;height:38px;background:#fff;border-radius:8px;display:flex;align-items:center;justify-content:center;
             font-size:20px;font-weight:bold;color:{badge_color};">筑</div>
        <div>
          <div style="color:#fff;font-size:19px;font-weight:600;letter-spacing:1px;">{sys_name}</div>
          <div style="color:rgba(255,255,255,.75);font-size:11px;">{sys_sub}</div>
        </div>
      </div>
      <div style="margin-left:auto;display:flex;align-items:center;gap:8px;color:#fff;font-size:13px;padding-left:20px;border-left:1px solid rgba(255,255,255,.3);">
        <div style="width:32px;height:32px;border-radius:50%;background:{ACCENT};color:#8B5E00;display:flex;align-items:center;
             justify-content:center;font-weight:bold;">{avatar_char}</div>
        {user_text}
      </div>
    </div>
    """, unsafe_allow_html=True)


def nav_bar(active: str = ""):
    """可点击顶部导航栏（蓝底白字）。使用原生 Streamlit button，点击无刷新切换页面。"""
    items = ["工作台", "审查任务", "知识库", "AI答疑", "报告中心", "后台管理"]
    # 注入导航栏容器与 button 样式（.zy-nav-host + div 指向其后的 columns block）
    st.markdown(
        f"""
        <div class="zy-nav-host" style="background:{PRIMARY};margin:0 -1.2rem 1rem;padding:0 24px;height:44px;"></div>
        <style>
        .zy-nav-host + div .stButton > button {{
            background: transparent !important;
            border: none !important;
            color: rgba(255,255,255,.9) !important;
            font-size: 14px !important;
            font-weight: 500 !important;
            padding: 10px 4px !important;
            border-radius: 0 !important;
        }}
        .zy-nav-host + div .stButton > button:hover {{
            background: rgba(255,255,255,.12) !important;
            color: #fff !important;
        }}
        .zy-nav-host + div .stButton > button:active {{
            background: rgba(255,255,255,.2) !important;
        }}
        .zy-nav-host + div .stButton > button[kind="primary"] {{
            background: transparent !important;
            color: #fff !important;
            font-weight: 700 !important;
            border-bottom: 2px solid {ACCENT} !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    # 导航按钮：非当前页可点击，当前页用 primary 高亮
    cols = st.columns([1, 1, 1, 1, 1, 1, 3])
    for i, name in enumerate(items):
        with cols[i]:
            if name == active:
                st.button(name, key=f"nav_{name}", use_container_width=True, type="primary", disabled=True)
            else:
                if st.button(name, key=f"nav_{name}", use_container_width=True):
                    st.session_state.page = name
                    st.rerun()


# ---------------- 页头（模板 .page-head） ----------------
def page_head(title: str, sub: str = ""):
    st.markdown(
        f"<div style='display:flex;align-items:baseline;gap:14px;margin-bottom:14px;'>"
        f"<h2 style='font-size:20px;color:#111827;margin:0;'>{title}</h2>"
        f"<span style='color:{MUTED};font-size:13px;'>{sub}</span></div>",
        unsafe_allow_html=True,
    )


# ---------------- 卡片标题（模板 .card h3） ----------------
def card_title(text: str, blue: bool = False, extra: str = ""):
    color = PRIMARY if blue else GOV
    st.markdown(
        f"<h3 style='font-size:15px;color:#111827;margin:0 0 12px;padding-left:10px;"
        f"border-left:4px solid {color};'>{text}"
        f"<span style='font-size:11px;color:#9CA3AF;font-weight:400;margin-left:8px;'>{extra}</span></h3>",
        unsafe_allow_html=True,
    )


# ---------------- 统计卡片（模板 .stat 网格） ----------------
def stat_cards(stats):
    """stats: [{label, value, unit, gov, trend}]，按模板 grid-4 渲染 HTML 卡片。"""
    n = len(stats) or 1
    cells = ""
    for s in stats:
        bar = GOV if s.get("gov") else PRIMARY
        unit = f"<span style='font-size:13px;color:#9CA3AF;font-weight:400'> {s.get('unit', '')}</span>" if s.get("unit") else ""
        trend = f"<div style='font-size:11px;color:{OK_GREEN};'>{s['trend']}</div>" if s.get("trend") else ""
        cells += (
            f"<div style='background:#fff;border-radius:10px;padding:16px 18px;"
            f"box-shadow:0 1px 3px rgba(0,0,0,.06);position:relative;overflow:hidden;'>"
            f"<div style='position:absolute;left:0;top:0;bottom:0;width:4px;background:{bar};'></div>"
            f"<div style='color:{MUTED};font-size:12px;'>{s['label']}</div>"
            f"<div style='font-size:24px;font-weight:700;color:#111827;margin-top:4px;'>{s['value']}{unit}</div>"
            f"{trend}</div>"
        )
    st.markdown(
        f"<div style='display:grid;grid-template-columns:repeat({n},1fr);gap:16px;margin-bottom:16px;'>{cells}</div>",
        unsafe_allow_html=True,
    )


# ---------------- 标签（模板 .tag 四色体系） ----------------
_TAG_STYLES = {
    "blue": (BLUE_BG, PRIMARY, BLUE_BORDER),
    "red": (RED_BG, GOV, RED_BORDER),
    "green": (GREEN_BG, "#15803D", GREEN_BORDER),
    "gray": (GRAY_BG, MUTED, BORDER),
}


def tag(text: str, kind: str = "blue") -> str:
    bg, fg, bd = _TAG_STYLES.get(kind, _TAG_STYLES["blue"])
    return (f"<span style='display:inline-block;border-radius:4px;padding:2px 8px;font-size:11px;"
            f"background:{bg};color:{fg};border:1px solid {bd};'>{text}</span>")


# ---------------- 条文溯源标签（模板 .clause / .src） ----------------
def clause_tag(doc_id: str, clause_no: str) -> str:
    return (f"<span style='background:{BLUE_BG};color:#1E40AF;border:1px solid {BLUE_BORDER};"
            f"border-radius:4px;padding:1px 7px;font-size:11px;white-space:nowrap;'>"
            f"{doc_id} {clause_no}</span>")


# ---------------- HTML 表格（模板 table 样式） ----------------
def html_table(headers, rows, gov_head: bool = False, align_center_cols=()):
    """headers: [str]; rows: [[html]]，渲染模板同款表格。"""
    hbg = "#FFF5F5" if gov_head else BLUE_BG
    hfg = "#7F1D1D" if gov_head else "#1E3A8A"
    hbd = RED_BORDER if gov_head else BLUE_BORDER
    th = "".join(
        f"<th style='text-align:center'>{h}</th>" if i in align_center_cols else f"<th>{h}</th>"
        for i, h in enumerate(headers)
    )
    trs = ""
    for row in rows:
        tds = ""
        for i, cell in enumerate(row):
            style = "text-align:center;" if i in align_center_cols else ""
            tds += f"<td style='{style}'>{cell}</td>"
        trs += f"<tr>{tds}</tr>"
    st.markdown(
        f"<table class='zy-tbl' style='width:100%;border-collapse:collapse;font-size:13px;color:{TEXT};'>"
        f"<thead><tr style='background:{hbg};'>{th}</tr></thead>"
        f"<style>"
        f".zy-tbl {{ border:1px solid #D5DBE4; border-radius:8px; overflow:hidden; box-shadow:0 1px 2px rgba(0,0,0,.04); }}"
        f".zy-tbl thead th {{ background:{hbg} !important; color:{hfg} !important; text-align:left; padding:10px 12px;"
        f"font-size:12px; font-weight:600; white-space:nowrap;"
        f"border-bottom:2px solid {hbd}; border-right:1px solid {'#F3D9D9' if gov_head else '#D6E0F5'}; }}"
        f".zy-tbl thead th:last-child {{ border-right:none; }}"
        f".zy-tbl td {{ padding:10px 12px; vertical-align:top; color:{TEXT} !important;"
        f"border-bottom:1px solid #DDE3EB; border-right:1px solid #E8ECF2; }}"
        f".zy-tbl td:last-child {{ border-right:none; }}"
        f".zy-tbl tbody tr:last-child td {{ border-bottom:none; }}"
        f".zy-tbl tbody tr:nth-child(even) td {{ background:{'#FFFAFA' if gov_head else '#F7F9FC'}; }}"
        f".zy-tbl tbody tr:hover td {{ background:{'#FFF0F0' if gov_head else '#EDF3FF'}; }}"
        f"</style>"
        f"<tbody>{trs}</tbody></table>",
        unsafe_allow_html=True,
    )


# ---------------- 四色标记（模板 .mark） ----------------
def mark(symbol: str) -> str:
    color = {"✓": OK_GREEN, "!": WARN_ORANGE, "?": "#2563EB", "⊘": "#DC2626"}.get(symbol, PRIMARY)
    return (f"<span style='display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;"
            f"border-radius:50%;color:#fff;font-size:12px;font-weight:bold;background:{color};'>{symbol}</span>")


def four_color_legend():
    st.markdown(
        f"<div style='display:flex;gap:14px;margin-bottom:10px;flex-wrap:wrap;font-size:12px;color:#4B5563;'>"
        f"<span style='display:flex;align-items:center;gap:5px;'>{mark('✓')} 采纳（AI结论正确）</span>"
        f"<span style='display:flex;align-items:center;gap:5px;'>{mark('!')} 需确认（部分正确）</span>"
        f"<span style='display:flex;align-items:center;gap:5px;'>{mark('?')} 存疑（对照原文）</span>"
        f"<span style='display:flex;align-items:center;gap:5px;'>{mark('⊘')} 驳回（误报回流评测）</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


# ---------------- 免责声明（模板 .footer-note） ----------------
def footer_note(text: str = "本系统为 AI 辅助审查工具，所有结论须由持证工程师复核确认，不替代法定审查程序。"):
    st.markdown(
        f"<div style='text-align:center;color:#9CA3AF;font-size:11px;margin-top:8px;padding:12px;background:#fff;"
        f"border-radius:8px;border:1px dashed #D1D5DB;'>{text}</div>",
        unsafe_allow_html=True,
    )
