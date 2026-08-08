"""
RAG 检索引擎 — 向量语义检索版
- ChromaDB 持久化向量存储
- OpenAI 兼容 Embedding API（requests 直调，零额外依赖）
- FAQ 语义匹配 + 政策规则兜底
- Embedding 失败自动降级为关键词匹配
- 店主可：直接编辑 kb_config.yaml 或调用 API 更新知识库
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import yaml

from config import (
    OPENAI_API_KEY,
    EMBEDDING_BASE_URL,
    EMBEDDING_MODEL,
    HTTP_TIMEOUT,
)

KB_DIR = Path(__file__).parent
CHROMA_DB_DIR = KB_DIR / "chroma_db"


# ===================================================================
# Embedding Function（requests 直调，不依赖 openai 包）
# ===================================================================
class APIEmbeddingFunction:
    """OpenAI 兼容的 Embedding，使用 requests 直调"""

    def __init__(self, api_key: str = "", base_url: str = "", model: str = ""):
        self.api_key = api_key or OPENAI_API_KEY
        self.base_url = (base_url or EMBEDDING_BASE_URL).rstrip("/")
        self.model = model or EMBEDDING_MODEL
        self._available = bool(self.api_key)

    @property
    def available(self) -> bool:
        return self._available

    def __call__(self, input_texts: List[str]) -> List[List[float]]:
        """一次调用 embedding 接口，返回向量列表"""
        resp = requests.post(
            f"{self.base_url}/embeddings",
            json={"model": self.model, "input": input_texts},
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            timeout=HTTP_TIMEOUT,
        )
        if resp.status_code >= 500:
            self._available = False
            raise RuntimeError(f"Embedding 服务不可用: {resp.status_code}")
        resp.raise_for_status()
        data = resp.json()
        sorted_items = sorted(data["data"], key=lambda x: x["index"])
        return [item["embedding"] for item in sorted_items]


# ===================================================================
# RAG Engine
# ===================================================================
class RAGEngine:
    """向量优先的 RAG 检索引擎"""

    def __init__(self, config_path: str = ""):
        cfg_path = Path(config_path) if config_path else KB_DIR / "kb_config.yaml"
        self.config_path = cfg_path
        self.config: Dict[str, Any] = {}
        self.faq_index: List[Dict] = []

        # ChromaDB
        self.use_chroma = False
        self._collection = None
        self._embed_fn: Optional[APIEmbeddingFunction] = None

        self.reload()

    # ------------------------------------------------------------------
    # 初始化 ChromaDB
    # ------------------------------------------------------------------
    def _init_chroma(self):
        """初始化 ChromaDB（本地 ONNX 优先，API 可选）"""
        if self.use_chroma:
            return

        import chromadb

        _embed_fn_use = None
        embed_source = ""

        from config import OPENAI_BASE_URL
        if EMBEDDING_BASE_URL != OPENAI_BASE_URL:
            api_fn = APIEmbeddingFunction()
            if api_fn.available:
                _embed_fn_use = api_fn
                embed_source = f"API ({EMBEDDING_BASE_URL})"

        if not _embed_fn_use:
            from chromadb.utils import embedding_functions
            _embed_fn_use = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="shibing624/text2vec-base-chinese"
            )
            embed_source = "本地中文模型 (text2vec-base-chinese)"

        self._embed_fn = _embed_fn_use

        try:
            self._chroma_client = chromadb.PersistentClient(
                path=str(CHROMA_DB_DIR),
                settings=chromadb.Settings(anonymized_telemetry=False),
            )
            try:
                self._chroma_client.delete_collection("faq_knowledge")
            except Exception:
                pass
            self._collection = self._chroma_client.create_collection(
                name="faq_knowledge",
                embedding_function=self._embed_fn,
                metadata={"hnsw:space": "cosine"},
            )
            self.use_chroma = True
            print(f"[RAG] ChromaDB 初始化完成，嵌入: {embed_source}")
        except Exception as e:
            print(f"[RAG] ChromaDB 初始化失败，降级为关键词匹配: {e}")
            self.use_chroma = False

    # ------------------------------------------------------------------
    # 加载 & 索引
    # ------------------------------------------------------------------
    def reload(self):
        """重新加载知识库并重建向量索引"""
        if self.config_path.exists():
            with open(self.config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}

        faq_list = self.config.get("faq", [])
        self.faq_index = []
        for item in faq_list:
            self.faq_index.append({
                "question": item.get("question", ""),
                "answer": item.get("answer", ""),
                "keywords": self._tokenize(item.get("question", "")),
            })

        self._init_chroma()
        if self.use_chroma:
            self._build_vector_index(faq_list)

    def _build_vector_index(self, faq_list: List[Dict]):
        """将 FAQ 列表存入 ChromaDB"""
        if not faq_list:
            return
        questions = [item.get("question", "") for item in faq_list]
        answers = [item.get("answer", "") for item in faq_list]
        ids = [f"faq_{i}" for i in range(len(faq_list))]

        try:
            self._collection.add(
                ids=ids,
                documents=questions,
                metadatas=[
                    {"question": q, "answer": a}
                    for q, a in zip(questions, answers)
                ],
            )
            print(f"[RAG] 向量索引构建完成: {len(faq_list)} 条 FAQ")
        except Exception as e:
            print(f"[RAG] ChromaDB 写入失败，降级为关键词匹配: {e}")
            self.use_chroma = False

    # ------------------------------------------------------------------
    # 检索
    # ------------------------------------------------------------------
    def search(self, query: str, top_k: int = 3) -> List[Dict[str, str]]:
        """检索最相关的知识条目（向量优先）"""
        results: List[Dict] = []

        if self.use_chroma and self._collection:
            try:
                results += self._search_vector(query, top_k)
            except Exception:
                pass

        if len(results) < top_k:
            kw_results = self._search_faq(query, top_k)
            seen_questions = {r.get("question", "") for r in results}
            for r in kw_results:
                if r.get("question", "") not in seen_questions:
                    results.append(r)
                    if len(results) >= top_k:
                        break

        results += self._search_policy(query)

        return results[:top_k]

    def _search_vector(self, query: str, top_k: int) -> List[Dict]:
        """ChromaDB 向量相似度检索"""
        chroma_results = self._collection.query(
            query_texts=[query],
            n_results=top_k,
        )
        items = []
        ids_list = chroma_results.get("ids", [[]])[0]
        metas_list = chroma_results.get("metadatas", [[]])[0]
        distances = chroma_results.get("distances", [[]])[0]

        for i, meta in enumerate(metas_list):
            question = meta.get("question", "") if meta else ""
            answer = meta.get("answer", "") if meta else ""
            distance = distances[i] if i < len(distances) else 1.0
            score = round(1 - distance, 4)
            items.append({
                "type": "faq",
                "question": question,
                "answer": answer,
                "score": score,
            })
        return items

    def _search_faq(self, query: str, top_k: int) -> List[Dict]:
        """关键词匹配（降级方案）"""
        query_tokens = set(self._tokenize(query))
        scored = []
        for item in self.faq_index:
            overlap = len(query_tokens & set(item["keywords"]))
            if overlap > 0:
                scored.append((overlap, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {
                "type": "faq",
                "question": item["question"],
                "answer": item["answer"],
                "score": round(score / max(len(query_tokens), 1), 2),
            }
            for score, item in scored[:top_k]
        ]

    def _search_policy(self, query: str) -> List[Dict]:
        """搜索政策类信息（规则匹配）"""
        results = []
        query_lower = query.lower()

        if any(w in query_lower for w in ["退款", "退货", "退钱", "退", "换货"]):
            rp = self.config.get("refund_policy") or {}
            text = (
                f"退货政策：{rp.get('return_shipping_buyer', '')}\n"
                f"质量问题：{rp.get('return_shipping_seller', '')}\n"
                f"退款时效：{rp.get('refund_timeline', '')}\n"
                f"不支持退货的商品：{'、'.join(rp.get('no_return_items', []))}"
            )
            results.append({"type": "policy", "question": "退款退货政策", "answer": text, "score": 1.0})

        if any(w in query_lower for w in ["发货", "物流", "快递", "到哪", "配送", "包邮", "签收"]):
            sh = self.config.get("shipping") or {}
            text = (
                f"快递公司：{sh.get('default_company', '')}\n"
                f"发货时效：{sh.get('delivery_time', '')}\n"
                f"包邮门槛：满{sh.get('free_shipping_min', 99)}元包邮"
            )
            results.append({"type": "policy", "question": "物流配送信息", "answer": text, "score": 1.0})

        if any(w in query_lower for w in ["几点", "时间", "上班", "营业", "客服在吗"]):
            wh = self.config.get("work_hours") or {}
            text = f"客服在线时间：{wh.get('online', '')}。{wh.get('offline_reply', '')}"
            results.append({"type": "policy", "question": "工作时间", "answer": text, "score": 1.0})

        return results

    # ------------------------------------------------------------------
    # 获取上下文
    # ------------------------------------------------------------------
    def get_context(self, query: str, max_items: int = 3) -> str:
        """获取查询相关的知识上下文（供 LLM 使用）"""
        items = self.search(query, max_items)
        if not items:
            return ""
        lines = ["以下是店铺知识库中与顾客咨询相关的内容："]
        for item in items:
            score_str = f" [相似度:{item.get('score', 0)}]" if item.get("score") else ""
            lines.append(
                f"- [{item.get('type', 'faq')}]{score_str} "
                f"{item.get('question', '')}: {item.get('answer', '')}"
            )
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # 管理接口
    # ------------------------------------------------------------------
    def get_config(self) -> Dict:
        return self.config

    def update_config(self, new_config: Dict):
        """更新知识库配置并保存，同时重建向量索引"""
        self.config = new_config
        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(new_config, f, allow_unicode=True, default_flow_style=False)
        self.reload()

    def add_faq(self, question: str, answer: str):
        """添加 FAQ → 写入 YAML + ChromaDB"""
        faq_list = self.config.get("faq", [])
        faq_list.append({"question": question, "answer": answer})
        self.config["faq"] = faq_list

        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.config, f, allow_unicode=True, default_flow_style=False)

        if self.use_chroma and self._collection:
            try:
                idx = len(faq_list) - 1
                self._collection.add(
                    ids=[f"faq_{idx}"],
                    documents=[question],
                    metadatas=[{"question": question, "answer": answer}],
                )
            except Exception:
                pass

        self.faq_index.append({
            "question": question,
            "answer": answer,
            "keywords": self._tokenize(question),
        })

    def promote_learned(self, learned_record: dict):
        """将学习记录归档到 FAQ（已存在则更新答案，避免重复）"""
        question = learned_record.get("question", "")
        answer = learned_record.get("answer", "")
        faq_list = self.config.get("faq", [])
        existing = next((f for f in faq_list if f["question"] == question), None)
        if existing:
            existing["answer"] = answer
            self.update_config(self.config)
        else:
            self.add_faq(question, answer)

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """中文分词备用（向量失败时的降级方案）"""
        chars = list(text.replace(" ", ""))
        tokens = chars[:]
        for i in range(len(chars) - 1):
            tokens.append(chars[i] + chars[i + 1])
        return tokens


# ===================================================================
# 全局实例
# ===================================================================
_default_rag = None


def get_rag() -> RAGEngine:
    global _default_rag
    if _default_rag is None:
        _default_rag = RAGEngine()
    return _default_rag
