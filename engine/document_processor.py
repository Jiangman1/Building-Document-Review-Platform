# -*- coding: utf-8 -*-
"""
智审云筑 - 多格式文档解析 + 清洗管道
======================================
PDF（PyMuPDF 优先 + pypdf 兜底 + OCR 兜底）/ DOCX（python-docx）/ MD / TXT。
统一输出纯文本，进入清洗管道：去页眉页脚、去重复空行、表格转线性文本。
"""
import re
from pathlib import Path

from app import config


class DocumentProcessor:
    """统一入口：parse(path) -> {"text": str, "pages": int, "meta": dict}"""

    SUPPORTED = {".pdf", ".docx", ".md", ".txt"}

    def parse(self, file_path, filename=None):
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix not in self.SUPPORTED:
            raise ValueError(f"不支持的文件类型 {suffix}，支持: {self.SUPPORTED}")
        text = self._route(path, suffix)
        text = self.clean(text)
        return {"text": text, "pages": self._count_pages(text), "meta": {"filename": filename or path.name}}

    def _route(self, path, suffix):
        if suffix == ".pdf":
            return self._parse_pdf(path)
        if suffix == ".docx":
            return self._parse_docx(path)
        if suffix == ".md":
            return path.read_text(encoding="utf-8", errors="ignore")
        return path.read_text(encoding="utf-8", errors="ignore")

    # ---------- PDF ----------
    def _parse_pdf(self, path):
        text = self._parse_pdf_pymupdf(path)
        if len(text.strip()) < 20:
            text = self._parse_pdf_pypdf(path)
        if len(text.strip()) < 20:
            text = self._parse_pdf_ocr(path)
        return text

    def _parse_pdf_pymupdf(self, path):
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(path))
            pages = []
            for page in doc:
                pages.append(page.get_text("text"))
            return "\n".join(pages)
        except Exception:
            return ""

    def _parse_pdf_pypdf(self, path):
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception:
            return ""

    def _parse_pdf_ocr(self, path):
        """扫描件 OCR 兜底（需要 pytesseract + tesseract 本体，缺失时降级提示）。"""
        try:
            import fitz
            import pytesseract
            from PIL import Image
            import io
            doc = fitz.open(str(path))
            parts = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                parts.append(pytesseract.image_to_string(img, lang="chi_sim+eng"))
            return "\n".join(parts)
        except Exception:
            return "[OCR 未安装：pytesseract 或 tesseract-ocr 缺失，扫描件需人工转录]"

    # ---------- DOCX ----------
    def _parse_docx(self, path):
        try:
            import docx
            d = docx.Document(str(path))
            parts = []
            for para in d.paragraphs:
                if para.text.strip():
                    parts.append(para.text.strip())
            # 表格转线性文本
            for table in d.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells]
                    parts.append(" | ".join(cells))
            return "\n".join(parts)
        except Exception as e:
            return f"[DOCX 解析失败: {e}]"

    # ---------- 清洗 ----------
    def clean(self, text):
        if not text:
            return ""
        # 统一换行
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # 去页眉页脚：常见行首页码
        lines = []
        for ln in text.split("\n"):
            s = ln.strip()
            if re.fullmatch(r"[-—–_]*\s*第?\s*\d+\s*页?\s*[-—–_]*", s):
                continue
            if re.fullmatch(r"\d{1,3}", s) and len(s) <= 3:
                continue
            lines.append(s)
        # 去重复空行
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
        # 去连续空白
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        return cleaned.strip()

    def _count_pages(self, text):
        return max(1, len(text) // 1500)


# 单例
processor = DocumentProcessor()
