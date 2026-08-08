"""
持续学习存储
- 人工解决问题后，记录 Q&A 对
- 支持审核批准 → 自动写入 FAQ
- 模型越用越聪明
"""
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime

STORE_PATH = Path(__file__).parent / "learned_store.json"


class LearnedStore:
    """学习记录存储（JSON 文件）"""

    def __init__(self, path: Path = STORE_PATH):
        self.path = path
        self._ensure()

    def _ensure(self):
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")

    def _read(self) -> List[Dict]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _write(self, data: List[Dict]):
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add(self, question: str, answer: str = "", context: str = "",
            session_id: str = "", intent: str = "") -> Dict:
        """添加一条学习记录"""
        records = self._read()
        record = {
            "id": f"L-{int(time.time() * 1000)}",
            "question": question,
            "answer": answer,
            "context": context,
            "session_id": session_id,
            "intent": intent,
            "status": "pending",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "approved_at": None,
        }
        records.append(record)
        self._write(records)
        return record

    def get_pending(self) -> List[Dict]:
        """获取所有待审核的学习记录"""
        return [r for r in self._read() if r.get("status") == "pending"]

    def get_approved(self) -> List[Dict]:
        """获取已批准的学习记录"""
        return [r for r in self._read() if r.get("status") == "approved"]

    def get_all(self) -> List[Dict]:
        return self._read()

    def update_answer(self, record_id: str, answer: str) -> Optional[Dict]:
        """更新学习记录的答案"""
        records = self._read()
        for r in records:
            if r["id"] == record_id:
                r["answer"] = answer
                self._write(records)
                return r
        return None

    def approve(self, record_id: str) -> Optional[Dict]:
        """批准 → 状态改为 approved"""
        records = self._read()
        for r in records:
            if r["id"] == record_id:
                r["status"] = "approved"
                r["approved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._write(records)
                return r
        return None

    def reject(self, record_id: str) -> Optional[Dict]:
        """驳回 → 状态改为 rejected"""
        records = self._read()
        for r in records:
            if r["id"] == record_id:
                r["status"] = "rejected"
                self._write(records)
                return r
        return None

    def delete(self, record_id: str) -> bool:
        """删除记录"""
        records = self._read()
        new_records = [r for r in records if r["id"] != record_id]
        if len(new_records) < len(records):
            self._write(new_records)
            return True
        return False


# 全局实例
_store: Optional[LearnedStore] = None


def get_learned_store() -> LearnedStore:
    global _store
    if _store is None:
        _store = LearnedStore()
    return _store
