"""
知识库管理 API：CRUD + 文档上传/删除
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.models.user import User
from backend.models.knowledge_base import KnowledgeBase
from backend.models.document import Document
from backend.schemas.kb import KBCreateRequest, KBUpdateRequest, KBInfo, DocumentInfo, FAQAddRequest
from backend.dependencies import get_current_user
from backend.services.kb_service import (
    create_kb, delete_kb, upload_document, delete_document, add_faq,
)

router = APIRouter(prefix="/api/kb", tags=["知识库"])


# ===================================================================
# 知识库 CRUD
# ===================================================================
@router.get("")
async def list_kbs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """知识库列表"""
    result = await db.execute(select(KnowledgeBase).order_by(KnowledgeBase.created_at))
    kbs = result.scalars().all()

    items = []
    for kb in kbs:
        doc_count = (await db.execute(
            select(func.count(Document.id)).where(
                Document.knowledge_base_id == kb.id,
                Document.status == "ready",
            )
        )).scalar()
        items.append({
            "id": kb.id,
            "name": kb.name,
            "description": kb.description,
            "embedding_model": kb.embedding_model,
            "document_count": doc_count or 0,
            "created_at": kb.created_at.strftime("%Y-%m-%d %H:%M:%S") if kb.created_at else "",
        })

    return {"ok": True, "items": items}


@router.post("")
async def create_knowledge_base(
    req: KBCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建知识库"""
    kb = await create_kb(db, req.name, req.description)
    return {"ok": True, "kb_id": kb.id, "collection_name": kb.collection_name}


@router.delete("/{kb_id}")
async def delete_knowledge_base(
    kb_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除知识库（管理员），同步清除向量数据"""
    await delete_kb(db, kb_id)
    return {"ok": True, "message": "知识库已删除"}


# ===================================================================
# 文档管理
# ===================================================================
@router.get("/{kb_id}/documents")
async def list_documents(
    kb_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """知识库文档列表"""
    result = await db.execute(
        select(Document)
        .where(Document.knowledge_base_id == kb_id)
        .order_by(Document.created_at.desc())
    )
    docs = result.scalars().all()

    items = [
        {
            "id": d.id,
            "knowledge_base_id": d.knowledge_base_id,
            "filename": d.filename,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "status": d.status,
            "chunk_count": d.chunk_count,
            "error_message": d.error_message,
            "created_at": d.created_at.strftime("%Y-%m-%d %H:%M:%S") if d.created_at else "",
        }
        for d in docs
    ]
    return {"ok": True, "items": items}


@router.post("/{kb_id}/documents")
async def upload_document_api(
    kb_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传文档到知识库（管理员）"""
    doc = await upload_document(db, kb_id, file)
    return {
        "ok": True,
        "document": {
            "id": doc.id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "status": doc.status,
            "created_at": doc.created_at.strftime("%Y-%m-%d %H:%M:%S") if doc.created_at else "",
        },
    }


@router.delete("/{kb_id}/documents/{doc_id}")
async def delete_document_api(
    kb_id: int,
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除文档（管理员），同步清除向量数据"""
    await delete_document(db, kb_id, doc_id)
    return {"ok": True, "message": "文档已删除"}


# ===================================================================
# FAQ 管理（兼容旧接口 + 多知识库支持）
# ===================================================================
@router.post("/{kb_id}/faq")
async def add_faq_api(
    kb_id: int,
    req: FAQAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """添加 FAQ"""
    await add_faq(db, kb_id, req.question, req.answer)
    return {"ok": True, "message": "FAQ 已添加"}
