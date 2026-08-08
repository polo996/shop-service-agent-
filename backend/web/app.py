"""
Flask Web 入口
- / → 客服聊天界面
- /api/chat/stream → 流式 SSE 接口
- /admin → 知识库管理后台
"""
import json
import os
import time
from typing import Iterable

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, request, jsonify, Response, session

from config import FLASK_PORT, FLASK_SECRET_KEY, LANGGRAPH_API_URL, LANGGRAPH_GRAPH_NAME
from graph.llm_client import get_llm
from agents import create_all_agents
from knowledge_base.rag_engine import get_rag
from knowledge_base.learned_store import get_learned_store

app = Flask(__name__, template_folder="templates")
app.secret_key = FLASK_SECRET_KEY

# ---- 全局实例 ----
_llm = None
_agents = None
_rag = None


def _init():
    global _llm, _agents, _rag
    _llm = get_llm()
    _agents = create_all_agents(_llm)
    _rag = get_rag()


# ===================================================================
# 页面
# ===================================================================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/admin")
def admin():
    return render_template("admin.html")


# ===================================================================
# API — 流式聊天
# ===================================================================

def stream_chat_events(user_message: str, session_id: str = "") -> Iterable[str]:
    """
    真正的 token 级流式：
    1. Gateway 分析意图
    2. Orchestrator 路由
    3. 子 Agent 构建 prompt → LLM stream → token by token
    4. 完成后持久化
    """
    if not user_message.strip():
        yield f"data: {json.dumps({'error': '消息不能为空'})}\n\n"
        yield "data: [DONE]\n\n"
        return

    if _llm is None:
        yield f"data: {json.dumps({'error': 'LLM 未初始化，请配置 API Key'})}\n\n"
        yield "data: [DONE]\n\n"
        return

    try:
        gw = _agents["gateway"]
        orch = _agents["orchestrator"]

        # Step 1: Gateway 分析
        analysis = gw.analyze(user_message)
        intent = analysis.get("intent", "other")
        sentiment = analysis.get("sentiment", "neutral")
        extracted = analysis.get("extracted", {})

        yield f"data: {json.dumps({'type': 'status', 'status': 'analyzed', 'intent': intent, 'sentiment': sentiment})}\n\n"

        # Step 2: Orchestrator 路由 + 异常检测
        should_escalate, reason = orch.check_escalation(
            session_id, analysis,
            api_error=None,
            agent_error=None,
        )

        # 转人工
        if should_escalate or intent == "human_request":
            handoff = _agents["human_handoff"]
            result = handoff.handoff(
                reason=reason or "已为您转接人工客服",
                session_id=session_id,
                buyer_nick=extracted.get("buyer_nick", ""),
            )
            for ch in result["response"]:
                yield f"data: {json.dumps({'type': 'token', 'content': ch})}\n\n"
                time.sleep(0.02)
            yield f"data: {json.dumps({'type': 'done', 'agent': '人工客服', 'query_type': 'human_handoff'})}\n\n"
            yield "data: [DONE]\n\n"
            return

        # Step 3: 选 Agent + 构建上下文
        route = orch.route(analysis)
        rag_context = _rag.get_context(user_message)

        # ---------- 高置信度：直接用知识库答案，不走 LLM ----------
        best_results = _rag.search(user_message, top_k=1)
        if best_results and best_results[0].get("score", 0) > 0.7:
            best = best_results[0]
            direct_answer = best["answer"]
            agent_name = "知识库"
            yield f"data: {json.dumps({'type': 'status', 'status': 'matched', 'score': best.get('score'), 'source': best.get('question', '')[:30]})}\n\n"
            for token in direct_answer:
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
                time.sleep(0.02)
            yield f"data: {json.dumps({'type': 'done', 'agent': agent_name, 'query_type': intent, 'source': 'rag'})}\n\n"
            yield "data: [DONE]\n\n"
            return

        if route == "shopping_guide":
            sub = _agents["shopping_guide"]
        elif route == "logistics_order":
            sub = _agents["logistics_order"]
        elif route == "after_sales":
            sub = _agents["after_sales"]
        else:
            sub = _agents["shopping_guide"]

        # 构建带 RAG 上下文的 prompt
        from langchain_core.messages import HumanMessage, SystemMessage

        base_prompt = (
            f"你是{(_rag.config.get('shop') or {}).get('name', '小店')}的专业客服。\n"
            f"根据以下知识和顾客问题，给出专业、友好的回答。\n\n"
            f"店铺知识：\n{rag_context}\n\n"
            f"要求：简洁、准确、有帮助。如果知识库中没有答案，必须诚实告知，不得编造。"
        )

        messages = [
            SystemMessage(content=base_prompt),
            HumanMessage(content=f"顾客问题：{user_message}\n提取信息：{json.dumps(extracted, ensure_ascii=False)}"),
        ]

        # Step 4: 流式 LLM
        full_response = ""
        agent_name = sub.name if hasattr(sub, 'name') else "智能客服"

        for token in _llm.stream_invoke(messages):
            full_response += token
            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

        yield f"data: {json.dumps({'type': 'done', 'agent': agent_name, 'query_type': intent})}\n\n"

        # Step 5: 持久化到 LangGraph（如果需要）
        try:
            import requests as req
            search = req.post(
                f"{LANGGRAPH_API_URL}/assistants/search",
                json={"graph_id": LANGGRAPH_GRAPH_NAME, "limit": 1},
                timeout=5,
            )
            if search.status_code == 200:
                items = search.json()
                if items:
                    assistant_id = items[0]["assistant_id"]
                    thread = req.post(
                        f"{LANGGRAPH_API_URL}/threads",
                        json={},
                        timeout=5,
                    )
                    if thread.status_code == 200:
                        tid = thread.json().get("thread_id", "")
                        req.post(
                            f"{LANGGRAPH_API_URL}/threads/{tid}/runs",
                            json={
                                "assistant_id": assistant_id,
                                "input": {
                                    "messages": [
                                        {"role": "user", "content": user_message},
                                        {"role": "assistant", "content": full_response},
                                    ],
                                    "customer_query": user_message,
                                    "response": full_response,
                                    "current_agent": agent_name,
                                    "query_type": intent,
                                },
                            },
                            timeout=5,
                        )
        except Exception:
            pass

    except Exception as e:
        import traceback
        traceback.print_exc()
        yield f"data: {json.dumps({'error': str(e)})}\n\n"

    yield "data: [DONE]\n\n"


@app.route("/api/chat/stream", methods=["POST"])
def chat_stream():
    data = request.get_json() or {}
    msg = (data.get("message") or "").strip()
    sid = data.get("session_id", "")
    return Response(stream_chat_events(msg, sid), mimetype="text/event-stream")


# ===================================================================
# API — 知识库管理
# ===================================================================

@app.route("/api/kb/config", methods=["GET"])
def kb_get():
    return jsonify(_rag.get_config())


@app.route("/api/kb/config", methods=["POST"])
def kb_update():
    try:
        new_config = request.get_json()
        _rag.update_config(new_config)
        return jsonify({"ok": True, "message": "知识库已更新"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/kb/faq", methods=["POST"])
def kb_add_faq():
    try:
        data = request.get_json()
        _rag.add_faq(data["question"], data["answer"])
        return jsonify({"ok": True, "message": "FAQ 已添加"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ===================================================================
# API — 持续学习
# ===================================================================

_store = None


def _get_store():
    global _store
    if _store is None:
        _store = get_learned_store()
    return _store


@app.route("/api/learn/pending", methods=["GET"])
def learn_pending():
    return jsonify({"ok": True, "items": _get_store().get_pending()})


@app.route("/api/learn/all", methods=["GET"])
def learn_all():
    return jsonify({"ok": True, "items": _get_store().get_all()})


@app.route("/api/learn/<record_id>/answer", methods=["POST"])
def learn_answer(record_id):
    try:
        data = request.get_json()
        answer = (data.get("answer") or "").strip()
        if not answer:
            return jsonify({"ok": False, "error": "答案不能为空"}), 400
        result = _get_store().update_answer(record_id, answer)
        if result:
            return jsonify({"ok": True, "record": result})
        return jsonify({"ok": False, "error": "记录不存在"}), 404
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/learn/<record_id>/approve", methods=["POST"])
def learn_approve(record_id):
    try:
        store = _get_store()
        record = store.approve(record_id)
        if not record:
            return jsonify({"ok": False, "error": "记录不存在"}), 404
        if not record.get("answer", "").strip():
            return jsonify({"ok": False, "error": "请先填写答案再批准"}), 400
        _rag.promote_learned(record)
        return jsonify({"ok": True, "message": "已批准并写入知识库", "record": record})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/learn/<record_id>/reject", methods=["POST"])
def learn_reject(record_id):
    try:
        result = _get_store().reject(record_id)
        if result:
            return jsonify({"ok": True, "message": "已驳回"})
        return jsonify({"ok": False, "error": "记录不存在"}), 404
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


@app.route("/api/learn/<record_id>", methods=["DELETE"])
def learn_delete(record_id):
    try:
        ok = _get_store().delete(record_id)
        if ok:
            return jsonify({"ok": True, "message": "已删除"})
        return jsonify({"ok": False, "error": "记录不存在"}), 404
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 400


# ===================================================================
# API — 健康检查
# ===================================================================

@app.route("/api/health")
def health():
    return jsonify({
        "llm": _llm is not None,
    })


# ===================================================================
# 启动
# ===================================================================

if __name__ == "__main__":
    _init()
    print(f">>> 客服系统启动: http://localhost:{FLASK_PORT}")
    app.run(host="0.0.0.0", port=FLASK_PORT, debug=False)
