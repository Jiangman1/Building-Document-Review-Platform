# -*- coding: utf-8 -*-
"""
智审云筑 - 双阶段审查问询生成器（QueryGenerator）
==================================================
CDDRS 双阶段流程工程化：
Stage A（段落级）：对文档分段提取关键信息，生成针对性问询；
Stage B（条文级）：对每条现行规范条文生成"条文→文档"匹配问询。
输出统一 QueryItem {query, clause_ref, clause_text} 供检索与审查调用。
"""
from engine.key_info_extractor import KeyInfoExtractor


class QueryGenerator:
    def __init__(self):
        self.kie = KeyInfoExtractor()

    # ---------- Stage A：段落级问询 ----------
    def generate_paragraph_queries(self, paragraphs, clauses):
        """对文档关键段落生成问询。paragraphs: [str], clauses: [ {doc_id, clause_no, chunk_text} ]"""
        queries = []
        for para in paragraphs:
            if len(para) < 20:
                continue
            ki = self.kie.extract(para)
            topic = ki["title"]
            query = f"{topic}施工要求与验收规定 是否满足规范要求"
            queries.append({"query": query, "clause_ref": "", "clause_text": "", "src": "paragraph"})
        return queries

    # ---------- Stage B：条文级问询 ----------
    def generate_clause_queries(self, clauses, limit=None):
        """对每条现行条文生成匹配问询（用于全量扫描审查）。"""
        queries = []
        for c in clauses:
            ki = self.kie.extract(c["chunk_text"])
            q = {
                "query": f"{ki['title']}是否满足{c['doc_id']}第{c.get('clause_no','')}条要求",
                "clause_ref": f"{c['doc_id']} {c.get('clause_no','')}",
                "clause_text": c["chunk_text"],
                "src": "clause",
            }
            queries.append(q)
        if limit and len(queries) > limit:
            # 抽样：优先含强制性关键词的条文
            strong = [q for q in queries if any(k in q["clause_text"] for k in ("应", "必须", "严禁", "不得"))]
            rest = [q for q in queries if q not in strong]
            queries = (strong + rest)[:limit]
        return queries
