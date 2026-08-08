"""
文档解析器：.txt / .md / .pdf → 文本切片
"""
import io
from pathlib import Path
from typing import List, Dict, Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHUNK_SIZE, CHUNK_OVERLAP

# 支持的文件类型
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}
ALLOWED_MIME_TYPES = {
    "text/plain": "txt",
    "text/markdown": "md",
    "application/pdf": "pdf",
}


def parse_file(file_path: str, filename: str) -> List[Dict[str, Any]]:
    """
    解析文件 → 文本切片列表
    返回: [{"text": "...", "chunk_index": 0, "doc_name": "..."}]
    """
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的文件格式: {ext}，仅支持 {', '.join(ALLOWED_EXTENSIONS)}")

    raw_text = ""

    if ext == ".pdf":
        raw_text = _parse_pdf(file_path)
    elif ext in (".txt", ".md"):
        raw_text = _parse_text(file_path)

    if not raw_text.strip():
        raise ValueError("文件内容为空，无法解析")

    # 切片
    chunks = _split_text(raw_text, filename)
    return chunks


def _parse_text(file_path: str) -> str:
    """解析纯文本/Markdown 文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def _parse_pdf(file_path: str) -> str:
    """解析 PDF 文件（PyMuPDF）"""
    import fitz  # pymupdf

    doc = fitz.open(file_path)
    pages = []
    for page in doc:
        pages.append(page.get_text())
    doc.close()
    return "\n\n".join(pages)


def _split_text(text: str, doc_name: str) -> List[Dict[str, Any]]:
    """文本切片"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", ".", "!", "?", ";", " "],
    )
    chunks = splitter.split_text(text)

    return [
        {
            "text": chunk,
            "chunk_index": i,
            "doc_name": doc_name,
        }
        for i, chunk in enumerate(chunks)
    ]
