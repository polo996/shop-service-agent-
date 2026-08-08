"""
向量存储 — ChromaDB 增量版
- 每个知识库独立 collection
- 支持文档粒度增删
- 双模式嵌入：本地 ONNX（默认）/ API（可选）
"""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.api.types import EmbeddingFunction

from config import (
    OPENAI_API_KEY,
    EMBEDDING_BASE_URL,
    EMBEDDING_MODEL,
    OPENAI_BASE_URL,
    CHROMA_DB_DIR,
    HTTP_TIMEOUT,
)
from knowledge_base.rag_engine import APIEmbeddingFunction


class VectorStore:
    """增量向量存储 — 每个知识库一个 collection"""

    # 全局 ChromaDB 客户端（单例）
    _client: Optional[chromadb.PersistentClient] = None
    _embed_fn: Optional[EmbeddingFunction] = None
    _embed_source: str = ""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name
        self._collection: Optional[Any] = None
        self._init_client()
        self._ensure_collection()

    @classmethod
    def _init_client(cls):
        """初始化 ChromaDB 客户端和嵌入函数（单例）"""
        if cls._client is not None:
            return

        # 嵌入函数
        if EMBEDDING_BASE_URL and EMBEDDING_BASE_URL != OPENAI_BASE_URL:
            api_fn = APIEmbeddingFunction()
            if api_fn.available:
                cls._embed_fn = api_fn
                cls._embed_source = f"API ({EMBEDDING_BASE_URL})"

        if cls._embed_fn is None:
            from chromadb.utils import embedding_functions
            cls._embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="shibing624/text2vec-base-chinese"
            )
            cls._embed_source = "本地中文模型 (text2vec-base-chinese)"

        cls._client = chromadb.PersistentClient(
            path=str(CHROMA_DB_DIR),
            settings=chromadb.Settings(anonymized_telemetry=False),
        )
        print(f"[VectorStore] 初始化完成，嵌入: {cls._embed_source}")

    def _ensure_collection(self):
        """获取或创建 collection（不删除已有数据）"""
        try:
            self._collection = self._client.get_collection(
                name=self.collection_name,
                embedding_function=self._embed_fn,
            )
        except Exception:
            self._collection = self._client.create_collection(
                name=self.collection_name,
                embedding_function=self._embed_fn,
                metadata={"hnsw:space": "cosine"},
            )

    # ------------------------------------------------------------------
    # 文档级操作
    # ------------------------------------------------------------------
    def add_document(self, doc_id: int, chunks: List[Dict[str, Any]]):
        """
        增量添加文档切片
        chunks: [{"text": "...", "chunk_index": 0, "doc_name": "..."}]
        """
        if not chunks:
            return

        ids = [f"doc{doc_id}_chunk_{c['chunk_index']}" for c in chunks]
        documents = [c["text"] for c in chunks]
        metadatas = [
            {
                "doc_id": doc_id,
                "doc_name": c.get("doc_name", ""),
                "chunk_index": c["chunk_index"],
                "snippet": c["text"][:500],
            }
            for c in chunks
        ]

        self._collection.add(ids=ids, documents=documents, metadatas=metadatas)
        print(f"[VectorStore] 文档 {doc_id} 已入库: {len(chunks)} 个切片 → collection={self.collection_name}")

    def remove_document(self, doc_id: int):
        """按 doc_id 删除文档所有切片"""
        try:
            results = self._collection.get(where={"doc_id": doc_id})
            if results and results.get("ids"):
                self._collection.delete(ids=results["ids"])
                print(f"[VectorStore] 文档 {doc_id} 已删除: {len(results['ids'])} 个切片")
        except Exception as e:
            print(f"[VectorStore] 删除文档 {doc_id} 失败: {e}")

    def update_document(self, doc_id: int, chunks: List[Dict[str, Any]]):
        """更新文档：先删后加"""
        self.remove_document(doc_id)
        self.add_document(doc_id, chunks)

    # ------------------------------------------------------------------
    # 检索
    # ------------------------------------------------------------------
    def search(
        self, query: str, top_k: int = 5, doc_ids: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """
        向量检索
        doc_ids: 可选，限定只在这些文档中检索
        """
        where_filter = None
        if doc_ids:
            where_filter = {"doc_id": {"$in": doc_ids}}

        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=top_k,
                where=where_filter,
            )
        except Exception as e:
            print(f"[VectorStore] 检索失败: {e}")
            return []

        items = []
        ids_list = results.get("ids", [[]])[0]
        metadatas_list = results.get("metadatas", [[]])[0]
        documents_list = results.get("documents", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for i, meta in enumerate(metadatas_list):
            if meta is None:
                continue
            distance = distances[i] if i < len(distances) else 1.0
            score = round(1 - distance, 4)
            items.append({
                "doc_id": meta.get("doc_id"),
                "doc_name": meta.get("doc_name", ""),
                "chunk_index": meta.get("chunk_index", 0),
                "snippet": meta.get("snippet", ""),
                "text": documents_list[i] if i < len(documents_list) else "",
                "score": score,
            })
        return items

    # ------------------------------------------------------------------
    # FAQ 操作
    # ------------------------------------------------------------------
    def add_faq(self, question: str, answer: str):
        """添加 FAQ 条目"""
        import time
        ts = int(time.time() * 1000)
        self._collection.add(
            ids=[f"faq_{ts}"],
            documents=[question],
            metadatas=[{"question": question, "answer": answer, "type": "faq"}],
        )

    def search_faq(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """搜索 FAQ"""
        try:
            results = self._collection.query(query_texts=[query], n_results=top_k)
        except Exception:
            return []

        items = []
        metadatas_list = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        documents_list = results.get("documents", [[]])[0]

        for i, meta in enumerate(metadatas_list):
            if meta is None or meta.get("type") != "faq":
                continue
            distance = distances[i] if i < len(distances) else 1.0
            score = round(1 - distance, 4)
            items.append({
                "question": meta.get("question", ""),
                "answer": meta.get("answer", ""),
                "score": score,
                "type": "faq",
            })
        return items

    # ------------------------------------------------------------------
    # Collection 管理
    # ------------------------------------------------------------------
    def delete_collection(self):
        """删除整个 collection"""
        try:
            self._client.delete_collection(self.collection_name)
            print(f"[VectorStore] Collection {self.collection_name} 已删除")
        except Exception as e:
            print(f"[VectorStore] 删除 collection 失败: {e}")

    @classmethod
    def delete_collection_by_name(cls, name: str):
        """类方法：按名称删除 collection"""
        if cls._client is None:
            cls._init_client()
        try:
            cls._client.delete_collection(name)
        except Exception:
            pass
