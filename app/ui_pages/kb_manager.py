# -*- coding: utf-8 -*-
"""
知识库管理：规范列表 / 上传入库 / 检索调试。
UI 对齐《前端页面预览.html》：卡片 + 表格 + tag 状态标签 + 条文溯源 pill。
"""
import streamlit as st

from app import ui_client
from app.ui_theme import (
    BLUE_BG,
    BLUE_BORDER,
    card_title,
    clause_tag,
    html_table,
    page_head,
    stat_cards,
    tag,
)


def render():
    page_head("知识库管理", "规范条文按 doc_id + version 双键组织 · 检索自动过滤作废版本（历史可追溯）")

    tab_list, tab_upload, tab_debug = st.tabs(["📖 规范列表", "⬆️ 上传入库", "🔍 检索调试"])

    # ---------- 列表 ----------
    with tab_list:
        r = ui_client.kb_list()
        if not r.get("ok"):
            st.error(r.get("msg", "获取失败"))
            return
        docs = r.get("docs", [])
        stat_cards([
            {"label": "活动条文分块总数", "value": r.get("total_chunks", 0)},
            {"label": "收录规范", "value": len(docs), "unit": "部"},
            {"label": "现行版本", "value": sum(1 for d in docs if d.get("status") == "active"), "unit": "部"},
            {"label": "已作废（可追溯）", "value": sum(1 for d in docs if d.get("status") != "active"), "unit": "部", "gov": True},
        ])
        if not docs:
            st.warning("知识库为空，请先在「上传入库」页导入规范语料")
            return

        card_title("规范知识库 · 现行版本管理", blue=True)
        rows = []
        for d in docs:
            status = d.get("status", "active")
            status_tag = tag("现行", "green") if status == "active" else tag("已作废", "gray")
            rows.append([
                f"<b>{d['doc_id']}</b>",
                d.get("title", "") or "—",
                tag(d.get("version", "-"), "blue"),
                f"{d.get('clause_cnt', 0)} 条文",
                status_tag,
            ])
        html_table(["规范编号", "规范名称", "版本", "条文数", "状态"], rows, align_center_cols=(2, 3, 4))

        st.caption("操作区：作废后版本仍保留在库中供历史任务追溯，检索时自动过滤。")
        for d in docs:
            status = d.get("status", "active")
            c = st.columns([3, 1, 1])
            c[0].markdown(f"**{d['doc_id']}** {d.get('title', '')}")
            if status == "active":
                if c[1].button("作废", key=f"dep_{d['doc_id']}"):
                    ui_client.kb_set_status(d["doc_id"], "deprecated")
                    st.rerun()
            else:
                if c[1].button("恢复", key=f"act_{d['doc_id']}"):
                    ui_client.kb_set_status(d["doc_id"], "active")
                    st.rerun()
            if c[2].button("🗑 删除", key=f"del_{d['doc_id']}"):
                ui_client.kb_delete(d["doc_id"])
                st.rerun()

    # ---------- 上传 ----------
    with tab_upload:
        card_title("规范条文上传入库", extra="动态语义分块 → BGE-m3 向量化 → FAISS 增量重建")
        st.caption("支持 .txt 语料（按“条文号+条文内容”自动解析）或 .md。文件首行建议标注规范编号。")
        f = st.file_uploader("选择规范语料文件", type=["txt", "md"], key="kb_up", label_visibility="collapsed")
        c1, c2, c3 = st.columns(3)
        doc_id = c1.text_input("规范编号（doc_id）", placeholder="如 GB50016-2018")
        version = c2.text_input("版本号", placeholder="如 2018")
        title = c3.text_input("规范名称", placeholder="如 建筑设计防火规范")
        if st.button("入库并重建索引", type="primary") and f is not None:
            with st.spinner("解析条文 + 动态语义分块 + 向量化…"):
                r = ui_client.kb_upload(doc_id, version, title, f.getvalue(), f.name)
            if r.get("ok"):
                st.success(f"入库成功：{r['doc_id']} — {r['clauses']} 条文 → {r['chunks']} 分块")
            else:
                st.error(r.get("msg", "入库失败"))
        if not f:
            st.markdown(
                f"<div style='border:2px dashed {BLUE_BORDER};border-radius:10px;background:#FAFCFF;"
                f"padding:18px;text-align:center;color:#6B7280;font-size:12px;'>"
                f"未选择文件时，可直接调用 REST 接口：POST /api/kb/upload</div>",
                unsafe_allow_html=True,
            )

    # ---------- 检索调试 ----------
    with tab_debug:
        card_title("条文检索调试（GKGR 检索）", blue=True, extra="三级关键信息加权 + λ=0.5 评分融合 + LLM 重排序")
        q = st.text_input("检索查询", placeholder="如：冬季施工混凝土养护要求")
        if st.button("🔍 检索", type="primary") and q:
            r = ui_client.kb_search(q)
            if r.get("ok"):
                hits = r.get("hits", [])
                if not hits:
                    st.warning("未命中任何条文")
                for h in hits:
                    st.markdown(
                        f"{clause_tag(h['doc_id'], h['clause_no'])} — 相似度 {h['score']}",
                        unsafe_allow_html=True,
                    )
                    st.caption(h["chunk_text"][:120])
            else:
                st.error(r.get("msg", "检索失败"))
        st.markdown(
            f"<div style='background:{BLUE_BG};border:1px solid {BLUE_BORDER};border-radius:8px;"
            f"padding:10px 14px;font-size:12px;color:#1E3A8A;'>"
            f"检索结果仅返回现行版本条文；相似度基于 BGE-m3 向量余弦距离。</div>",
            unsafe_allow_html=True,
        )
