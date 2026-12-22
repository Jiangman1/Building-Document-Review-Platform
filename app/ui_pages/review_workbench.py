# -*- coding: utf-8 -*-
"""
审查工作台（四色标记复核）
============================
上传 → 发起审查 → 进度轮询 → 结构化结果 → 四色复核（✓采纳 / !修改 / ?待确认 / ⊘误报驳回）。
UI 对齐《前端页面预览.html》：统计卡片 / 上传区 / 四色图例 / 审查发现表 / 条文溯源。
"""
import time

import streamlit as st

from app import ui_client
from app.ui_theme import (
    BLUE_BG,
    BLUE_BORDER,
    MUTED,
    card_title,
    clause_tag,
    four_color_legend,
    html_table,
    mark,
    page_head,
    stat_cards,
    tag,
)

# 风险等级 → 模板色
_LEVEL_COLOR = {"严重": "#DC2626", "一般": "#D97706", "建议": "#16A34A"}


def _upload_zone():
    """模板 .upload-zone 风格上传区（Streamlit 控件承载交互）。"""
    st.markdown(
        f"<div style='border:2px dashed {BLUE_BORDER};border-radius:10px;background:#FAFCFF;"
        f"padding:18px 20px 6px;text-align:center;color:{MUTED};'>"
        f"<b style='color:#1A56DB;font-size:15px;display:block;margin-bottom:4px;'>拖拽待审文档到此处，或点击下方选择文件</b>"
        f"<span style='font-size:12px;'>支持 PDF / DOCX / MD / TXT · 单文件 ≤ 100MB · 审查引擎基于现行规范条文比对</span>"
        f"</div>",
        unsafe_allow_html=True,
    )
    uploaded = st.file_uploader(
        "上传待审文档（PDF / DOCX / MD / TXT）",
        type=["pdf", "docx", "md", "txt"],
        label_visibility="collapsed",
    )
    return uploaded


def _render_items(tid, task, items):
    """审查发现明细：模板同款四色复核工作台。"""
    card_title(
        "审查发现 · 人工复核工作台",
        extra=f"任务：{task.get('filename', '')} · 生成时间 {task.get('finished_at') or '-'}",
    )

    # 统计卡片（模板 .stat）
    stat_cards([
        {"label": "审查项总数", "value": len(items)},
        {"label": "严重", "value": sum(1 for i in items if i["level"] == "严重"), "unit": "项", "gov": True},
        {"label": "一般", "value": sum(1 for i in items if i["level"] == "一般"), "unit": "项"},
        {"label": "建议", "value": sum(1 for i in items if i["level"] == "建议"), "unit": "项"},
    ])

    # 复核进度 + 四色图例
    reviewed = sum(1 for i in items if i["mark"] != "?")
    st.progress(reviewed / max(len(items), 1))
    st.caption(f"已复核 {reviewed}/{len(items)} 项（默认未复核为 ? 待确认）")
    four_color_legend()

    # 明细表格（模板 table + .mark + .tag + .clause）
    rows = []
    for i in items:
        risk_color = _LEVEL_COLOR.get(i["level"], MUTED)
        rows.append([
            mark(i["mark"]),
            tag(i.get("dimension", "合规性"), "red" if i["level"] == "严重" else "blue"),
            i["issue_desc"][:120],
            f"<b style='color:{risk_color}'>{i['level']}</b>",
            clause_tag(i.get("clause_doc", i.get("clause_ref", "")), i.get("clause_no", "")),
        ])
    if rows:
        html_table(
            ["复核", "维度", "问题描述", "风险", "依据条文（溯源）"],
            rows,
            align_center_cols=(0, 3, 4),
        )
    st.caption("点击对应条目下方的四色按钮完成复核；⊘ 驳回的条目将回流评测集，形成数据飞轮。")

    # 逐项四色复核操作
    for item in items:
        with st.container(border=True):
            color = _LEVEL_COLOR.get(item["level"], MUTED)
            c = st.columns([1, 2, 1])
            c[0].markdown(
                f"{mark(item['mark'])} <b style='color:{color}'>#{item['issue_no']} {item['level']}</b>",
                unsafe_allow_html=True,
            )
            c[1].markdown(
                f"{clause_tag(item.get('clause_doc', item.get('clause_ref', '')), item.get('clause_no', ''))}  \n"
                f"**{item['clause_ref']}**"
            )
            c[2].markdown(f"当前标记：**{item['mark']}**")
            st.caption(f"证据：{item['evidence'][:80]}…")
            row = st.columns(4)
            if row[0].button("✓ 采纳", key=f"ok_{item['id']}", use_container_width=True):
                ui_client.submit_feedback(tid, item["id"], "✓")
                st.rerun()
            if row[1].button("! 需确认", key=f"warn_{item['id']}", use_container_width=True):
                ui_client.submit_feedback(tid, item["id"], "!")
                st.rerun()
            if row[2].button("? 待确认", key=f"q_{item['id']}", use_container_width=True):
                ui_client.submit_feedback(tid, item["id"], "?")
                st.rerun()
            if row[3].button("⊘ 驳回", key=f"x_{item['id']}", use_container_width=True):
                ui_client.submit_feedback(tid, item["id"], "⊘")
                st.rerun()
            with st.expander("🔍 条文溯源"):
                for s in item.get("sources", []):
                    st.markdown(
                        f"{clause_tag(s['doc_id'], s['clause_no'])}（相似度 {s.get('score', '-')}）",
                        unsafe_allow_html=True,
                    )
                    st.caption(s["excerpt"])


def render():
    page_head("审查工作台", "AI初审 → 人工复核闭环 · 所有结论100%条文溯源")

    # ---- 概览统计（默认即显示，后端未启动时显示占位 0） ----
    try:
        r = ui_client.review_history()
        tasks = r.get("tasks", []) if r.get("ok") else []
    except Exception:
        tasks = []
    total = len(tasks)
    done = sum(1 for t in tasks if t.get("status") == "done")
    items_sum = sum(t.get("item_count", 0) for t in tasks)
    stat_cards([
        {"label": "累计审查任务", "value": total, "unit": "个"},
        {"label": "已完成审查", "value": done, "unit": "个", "trend": "↑ 实时"},
        {"label": "累计发现问题", "value": items_sum, "unit": "项"},
        {"label": "知识库版本", "value": "v1.0", "unit": ""},
    ])

    # ---- 上传 + 发起 ----
    st.markdown("<div style='background:#fff;border-radius:10px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,.06);margin-bottom:16px;'>", unsafe_allow_html=True)
    card_title("智能审查流水线", extra="文档解析 → 审查问询生成 → GKGR 知识检索 → 偏差检测分析 → 修订建议")
    uploaded = _upload_zone()
    st.markdown("</div>", unsafe_allow_html=True)

    if uploaded is not None:
        if st.button("🚀 上传并发起审查", type="primary"):
            with st.spinner("上传中…"):
                r = ui_client.upload_file(uploaded)
            if r.get("ok"):
                st.session_state["doc_id"] = r["doc_id"]
                st.session_state["upload_info"] = r
                st.success(f"上传成功：{r['filename']}（{r['size']} 字节）")
            else:
                st.error(r.get("msg", "上传失败"))
                return

    if "upload_info" in st.session_state:
        info = st.session_state["upload_info"]
        st.markdown(
            f"<div style='background:{BLUE_BG};border:1px solid {BLUE_BORDER};border-radius:8px;"
            f"padding:10px 14px;font-size:13px;color:#1E3A8A;margin-bottom:10px;'>"
            f"📄 待审文档：<b>{info['filename']}</b> — 点击下方按钮发起审查任务</div>",
            unsafe_allow_html=True,
        )
        if st.button("⚡ 发起审查任务", type="primary"):
            r = ui_client.start_review(st.session_state["doc_id"])
            if r.get("ok"):
                st.session_state["task_id"] = r["task_id"]
                st.session_state["phase"] = "running"
                st.success(f"任务已发起：{r['task_id']}")
            else:
                st.error(r.get("msg", "发起失败"))

    # ---- 进度轮询 ----
    if st.session_state.get("phase") == "running":
        tid = st.session_state["task_id"]
        progress_bar = st.progress(0)
        status_text = st.empty()
        for _ in range(120):
            r = ui_client.review_status(tid)
            if not r.get("ok"):
                st.error("任务查询失败")
                break
            t = r["task"]
            progress_bar.progress(t["progress"] / 100.0)
            status_text.caption(f"步骤：{t['step']} | 状态：{t['status']} | 进度 {t['progress']}%")
            if t["status"] in ("done", "failed"):
                if t["status"] == "failed":
                    st.error("审查失败，请查看服务日志")
                    st.session_state["phase"] = None
                else:
                    st.session_state["phase"] = "done"
                    st.balloons()
                break
            time.sleep(0.5)
        st.rerun()

    # ---- 结果展示与复核 ----
    if st.session_state.get("phase") == "done":
        tid = st.session_state.get("task_id")
        r = ui_client.review_result(tid)
        if not r.get("ok"):
            st.error("结果获取失败")
            return
        task, items = r["task"], r["items"]
        st.markdown("---")
        _render_items(tid, task, items)
        c1, c2 = st.columns(2)
        if c1.button("✅ 提交复核结果", type="primary", use_container_width=True):
            st.success("复核结果已提交，感谢反馈")
        if c2.button("📥 导出审查报告（DOCX）", use_container_width=True):
            st.info(f"导出接口：GET /api/report/export/{tid}（报告自动附条文溯源附录与免责声明）")

    # ---- 审查记录 ----
    st.markdown("---")
    card_title("审查记录", blue=True)
    try:
        r = ui_client.review_history()
    except Exception as e:
        r = {"ok": False, "msg": f"请求异常：{e}"}
    if not r.get("ok"):
        st.warning(r.get("msg", "加载审查记录失败，请确认后端服务已启动"))
    else:
        tasks = r.get("tasks", [])
        if not tasks:
            st.info("暂无审查记录，可在上方上传文档发起审查")
        else:
            rows = []
            status_kind = {
                "done": "green",
                "failed": "red",
                "running": "blue",
                "pending": "gray",
            }
            for t in tasks:
                rows.append([
                    t.get("id", "")[:12],
                    t.get("filename", "-"),
                    t.get("created_at", "-"),
                    tag(t.get("status", "-"), status_kind.get(t.get("status"), "gray")),
                    tag(f"{t.get('item_count', 0)} 项", "blue"),
                ])
            html_table(
                ["任务ID", "文件名", "创建时间", "状态", "发现数"],
                rows,
                align_center_cols=(3, 4),
            )
