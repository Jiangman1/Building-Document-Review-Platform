# -*- coding: utf-8 -*-
"""
AI 答疑助手：RAG 检索 + LLM 生成 + 逐句条文溯源。
UI 对齐《前端页面预览.html》：问答气泡（用户右侧蓝底 / AI 左侧浅蓝框）+ .src 条文溯源标签。
"""
import streamlit as st

from app import ui_client
from app.ui_theme import (
    BLUE_BORDER,
    OK_GREEN,
    PRIMARY,
    card_title,
    page_head,
)

_SRC_PILL = (
    "<span style='display:inline-flex;align-items:center;gap:4px;background:#fff;"
    "border:1px solid {BLUE_BORDER};color:#1E40AF;font-size:11px;border-radius:4px;"
    "padding:2px 8px;margin:6px 5px 0 0;'>📚 {doc} {clause}</span>"
)


def _bubble(role: str, content: str, sources=None, confidence=None):
    """渲染模板 .msg 气泡；sources 渲染为 .src 溯源标签。"""
    if role == "user":
        style = (
            "align-self:flex-end;background:#1A56DB;color:#fff;"
            "border-bottom-right-radius:2px;"
        )
        body = content
    else:
        style = (
            "align-self:flex-start;background:#F0F5FF;border:1px solid #C7D9F5;"
            "color:#1F2937;border-bottom-left-radius:2px;"
        )
        body = content.replace("\n", "<br>")
    src_html = ""
    for s in sources or []:
        src_html += _SRC_PILL.format(
            BLUE_BORDER=BLUE_BORDER, doc=s["doc_id"], clause=s["clause_no"]
        )
    conf_html = ""
    if confidence is not None:
        conf_html = (
            f"<div style='margin-top:6px;font-size:11px;color:{OK_GREEN};'>"
            f"整体置信度 {confidence} · 检索命中 {len(sources or [])} 条现行条文 · 无作废版本引用</div>"
        )
    return (
        f"<div style='max-width:88%;padding:11px 14px;border-radius:10px;line-height:1.7;"
        f"font-size:13px;margin-bottom:12px;{style}'>{body}{src_html}{conf_html}</div>"
    )


def _render_history():
    msgs = st.session_state.get("qa_msgs", [])
    html = "<div style='display:flex;flex-direction:column;gap:0;'>"
    for m in msgs:
        html += _bubble(
            m["role"],
            m["content"],
            m.get("sources"),
            m.get("confidence"),
        )
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


def render():
    page_head("AI 答疑助手", "RAG 溯源问答 · 逐句标注条文来源 · 杜绝无依据输出")

    # 对话历史（session 内）
    if "qa_msgs" not in st.session_state:
        st.session_state["qa_msgs"] = []

    st.markdown(
        "<div style='background:#fff;border-radius:10px;padding:18px 20px;"
        "box-shadow:0 1px 3px rgba(0,0,0,.06);margin-bottom:14px;'>",
        unsafe_allow_html=True,
    )
    card_title("智能问答", extra="每条回答附条文来源溯源")

    # 预设问题（模板工程问题速查）——st.pills 胶囊，点击即自动提问
    presets = {
        "冬季施工养护": "冬季施工混凝土养护有什么要求？",
        "基坑防护栏杆": "基坑开挖深度超过多少米需要设置防护栏杆？",
        "焊缝外观检查": "焊缝外观质量检查包括哪些缺陷？",
        "消防电梯设置": "消防电梯在什么条件下必须设置？",
        "消防登高场地": "高层建筑消防车登高操作场地有什么要求？",
    }
    # 上一轮点过胶囊：在 widget 实例化前复位选中态，允许重复点击
    if st.session_state.pop("_qa_reset_pill", False):
        st.session_state["qa_preset"] = None
    picked = st.pills(
        "常见工程问题速查（点击直接提问）",
        list(presets.keys()),
        key="qa_preset",
    )
    if picked:
        st.session_state["qa_input"] = presets[picked]
        st.session_state["_qa_reset_pill"] = True
        st.rerun()

    _render_history()

    question = st.chat_input("输入工程问题，AI 将引用现行规范条文作答…")
    if st.session_state.get("qa_input"):
        question = st.session_state.pop("qa_input")

    if question:
        st.session_state["qa_msgs"].append({"role": "user", "content": question})
        with st.spinner("检索规范条文 + 生成回答…"):
            r = ui_client.qa_ask(question)
        if r.get("ok"):
            st.session_state["qa_msgs"].append({
                "role": "assistant",
                "content": r["answer"],
                "sources": r.get("sources", []),
                "confidence": r.get("confidence"),
            })
            st.rerun()
        else:
            st.error(r.get("msg", "调用失败"))

    if st.session_state["qa_msgs"] and st.button("🧹 清空对话"):
        st.session_state["qa_msgs"] = []
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)
