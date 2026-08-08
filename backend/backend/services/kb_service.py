"""
知识库服务：文档上传/解析/向量化全流程、知识库 CRUD
"""
import os
import shutil
from pathlib import Path
from typing import Optional

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import UPLOAD_DIR, MAX_UPLOAD_SIZE_MB
from backend.models.knowledge_base import KnowledgeBase
from backend.models.document import Document
from backend.core.vector_store import VectorStore
from backend.core.document_parser import parse_file, ALLOWED_EXTENSIONS


async def ensure_default_kb():
    """确保默认知识库存在"""
    from backend.database import async_session_factory
    async with async_session_factory() as db:
        result = await db.execute(
            select(KnowledgeBase).where(KnowledgeBase.name == "默认知识库")
        )
        kb = result.scalar_one_or_none()
        if kb is None:
            kb = KnowledgeBase(
                name="默认知识库",
                description="系统默认知识库，包含店铺常见问题",
                collection_name="kb_default",
            )
            db.add(kb)
            await db.commit()
            print("[OK] 默认知识库已创建")
        else:
            print("[OK] 默认知识库已存在")
        return kb


async def ensure_sample_documents():
    """确保默认知识库中有示例文档（首次启动时自动导入并向量化）"""
    from backend.database import async_session_factory

    # 示例文档目录：优先 backend 包同级的"知识库示例文档/"
    sample_dir = Path(__file__).parent.parent.parent / "知识库示例文档"
    if not sample_dir.exists():
        sample_dir = Path(__file__).parent.parent / "知识库示例文档"

    if not sample_dir.exists():
        print("[INFO] 未找到示例文档目录，跳过自动导入")
        return

    sample_files = [f for f in sample_dir.iterdir() if f.is_file()]
    if not sample_files:
        return

    async with async_session_factory() as db:
        # 获取默认知识库
        result = await db.execute(
            select(KnowledgeBase).where(KnowledgeBase.name == "默认知识库")
        )
        kb = result.scalar_one_or_none()
        if kb is None:
            print("[WARN] 默认知识库不存在，跳过示例文档导入")
            return

        imported_count = 0
        for file_path in sample_files:
            ext = file_path.suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                continue

            filename = file_path.name

            # 检查是否已导入（按文件名去重）
            existing = await db.execute(
                select(Document).where(
                    Document.knowledge_base_id == kb.id,
                    Document.filename == filename,
                )
            )
            if existing.scalar_one_or_none():
                print(f"[INFO] 示例文档已存在，跳过: {filename}")
                continue

            file_size = file_path.stat().st_size

            # 创建 Document 记录
            doc = Document(
                knowledge_base_id=kb.id,
                filename=filename,
                file_type=ext.lstrip("."),
                file_size=file_size,
                status="processing",
            )
            db.add(doc)
            await db.flush()
            await db.refresh(doc)

            # 复制文件到上传目录
            upload_dir = Path(UPLOAD_DIR) / str(kb.id)
            upload_dir.mkdir(parents=True, exist_ok=True)
            dest_path = upload_dir / f"{doc.id}_{filename}"
            shutil.copy2(str(file_path), str(dest_path))
            doc.file_path = str(dest_path)
            await db.flush()

            # 解析 → 向量化
            try:
                chunks = parse_file(str(dest_path), filename)
                vs = VectorStore(kb.collection_name)
                vs.add_document(doc.id, chunks)

                doc.status = "ready"
                doc.chunk_count = len(chunks)
                imported_count += 1
                print(f"[OK] 示例文档已导入: {filename} ({len(chunks)} 个切片)")
            except Exception as e:
                doc.status = "failed"
                doc.error_message = str(e)
                print(f"[ERROR] 示例文档导入失败: {filename}: {e}")

            await db.flush()

        if imported_count > 0:
            await db.commit()
            print(f"[OK] 共导入 {imported_count} 篇示例文档到默认知识库")


async def create_kb(db: AsyncSession, name: str, description: str) -> KnowledgeBase:
    """创建知识库"""
    import re
    # collection_name: 英文 + 数字
    safe_name = re.sub(r'[^a-zA-Z0-9_]', '_', name.lower()) or "kb_auto"
    safe_name = f"kb_{safe_name}"

    # 检查 collection_name 唯一
    existing = (await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.collection_name == safe_name)
    )).scalar_one_or_none()
    if existing:
        import time
        safe_name = f"{safe_name}_{int(time.time())}"

    kb = KnowledgeBase(name=name, description=description, collection_name=safe_name)
    db.add(kb)
    await db.flush()
    await db.refresh(kb)
    return kb


async def delete_kb(db: AsyncSession, kb_id: int):
    """删除知识库及其向量数据"""
    kb = (await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
    )).scalar_one_or_none()
    if kb is None:
        raise ValueError("知识库不存在")

    # 删除 ChromaDB collection
    VectorStore.delete_collection_by_name(kb.collection_name)

    # 删除文档文件
    docs = (await db.execute(
        select(Document).where(Document.knowledge_base_id == kb_id)
    )).scalars().all()
    for doc in docs:
        if doc.file_path and os.path.exists(doc.file_path):
            os.remove(doc.file_path)

    await db.delete(kb)
    await db.flush()


async def upload_document(db: AsyncSession, kb_id: int, file: UploadFile) -> Document:
    """上传文档 → 解析 → 向量化"""
    # 验证知识库
    kb = (await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
    )).scalar_one_or_none()
    if kb is None:
        raise ValueError("知识库不存在")

    # 验证文件类型
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的文件格式: {ext}，仅支持 {', '.join(ALLOWED_EXTENSIONS)}")

    # 验证大小
    contents = await file.read()
    file_size = len(contents)
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        raise ValueError(f"文件过大，最大 {MAX_UPLOAD_SIZE_MB}MB")

    # 创建 Document 记录（processing）
    doc = Document(
        knowledge_base_id=kb_id,
        filename=file.filename,
        file_type=ext.lstrip("."),
        file_size=file_size,
        status="processing",
    )
    db.add(doc)
    await db.flush()
    await db.refresh(doc)

    # 保存文件到磁盘
    upload_dir = Path(UPLOAD_DIR) / str(kb_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{doc.id}_{file.filename}"
    with open(file_path, "wb") as f:
        f.write(contents)
    doc.file_path = str(file_path)
    await db.flush()

    # 解析 → 向量化
    try:
        chunks = parse_file(str(file_path), file.filename)
        vs = VectorStore(kb.collection_name)
        vs.add_document(doc.id, chunks)

        doc.status = "ready"
        doc.chunk_count = len(chunks)
    except Exception as e:
        doc.status = "failed"
        doc.error_message = str(e)

    await db.flush()
    await db.refresh(doc)
    return doc


async def delete_document(db: AsyncSession, kb_id: int, doc_id: int):
    """删除文档及其向量数据"""
    kb = (await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
    )).scalar_one_or_none()
    if kb is None:
        raise ValueError("知识库不存在")

    doc = (await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.knowledge_base_id == kb_id,
        )
    )).scalar_one_or_none()
    if doc is None:
        raise ValueError("文档不存在")

    # 删除向量
    vs = VectorStore(kb.collection_name)
    vs.remove_document(doc.id)

    # 删除文件
    if doc.file_path and os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    await db.delete(doc)
    await db.flush()


async def add_faq(db: AsyncSession, kb_id: int, question: str, answer: str):
    """添加 FAQ → 向量存储"""
    kb = (await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id)
    )).scalar_one_or_none()
    if kb is None:
        raise ValueError("知识库不存在")

    vs = VectorStore(kb.collection_name)
    vs.add_faq(question, answer)
