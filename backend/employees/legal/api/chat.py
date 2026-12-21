"""法律员工（LangGraph 图）聊天流式适配。

HTTP 路由与会话管理在 app/api/chat.py；本模块只保留法律图特有的流式生成、
HITL 中断检测、崩溃续跑与收尾逻辑。
"""
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Optional

from employees.legal.agents.workflow import workflow
from app.services.chat import (
    record_messages as _record_messages,
    record_user_message as _record_user_message,
)
from shared.exceptions import AppException, ErrorCode, sse_error_event
from shared.llm.usage_tracker import usage_var
from shared.models.chat import ChatSession

logger = logging.getLogger("app.error")


def _mark_ttft(marker: list, t0: float, trace_id: str | None) -> None:
    """TTFT（Time To First Token）：首个正文 token 相对请求开始的耗时。"""
    if not marker:
        marker.append((time.perf_counter() - t0) * 1000)
        logger.info("[%s] TTFT %.1fms", trace_id or "-", marker[0])


async def _event_to_sse(events, state: dict, ttft_marker: list,
                        started: float, trace_id: str | None):
    """把 workflow 统一事件流转成 SSE：stage 透传、qa_generation token 累积进正文。"""
    async for event in events:
        if event["type"] == "stage":
            stage = event["stage"]
            # 质量自检重试：第一版草稿作废，复位 API 侧缓冲并通知前端清空气泡
            if stage.get("stage") == "reflect" and stage.get("status") == "running":
                state["full_text"] = ""
                yield f"data: {json.dumps({'revision': True}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'stage': stage}, ensure_ascii=False)}\n\n"
            continue
        chunk, metadata = event["chunk"], event["metadata"]
        node = metadata.get("langgraph_node") if metadata else None
        if node == "qa_generation" and chunk.content:
            _mark_ttft(ttft_marker, started, trace_id)
            state["full_text"] += chunk.content
            yield f"data: {json.dumps({'content': chunk.content}, ensure_ascii=False)}\n\n"


async def _check_interrupt(session_id: str) -> Optional[dict]:
    """检查图是否被 interrupt 打断，返回 interrupt 数据或 None"""
    graph = workflow.get_graph()
    config = {"configurable": {"thread_id": session_id}}
    state = await graph.aget_state(config)

    # state.next 非空 = 图被 interrupt 暂停了，还有节点等待执行
    if state.next:
        tasks = state.tasks if hasattr(state, "tasks") else []
        if tasks and hasattr(tasks[0], "interrupts") and tasks[0].interrupts:
            return tasks[0].interrupts[0].value
    return None


async def _check_pending(session_id: str) -> dict:
    """探测会话是否有待恢复的图执行（durable execution 恢复探测）。

    - next 非空 + 有 interrupt → HITL 协作式中断（前端显示问答卡片）
    - next 非空 + 无 interrupt → 故障中断（崩溃/断线，前端显示「继续生成」按钮）
    - next 为空 → 图已结束，无可恢复内容
    """
    graph = workflow.get_graph()
    config = {"configurable": {"thread_id": session_id}}
    state = await graph.aget_state(config)
    if not state.next:
        return {"pending": False, "interrupted": False}
    tasks = state.tasks if hasattr(state, "tasks") else []
    interrupted = bool(
        tasks and hasattr(tasks[0], "interrupts") and tasks[0].interrupts
    )
    return {"pending": True, "interrupted": interrupted}


async def check_pending(session_id: str) -> dict:
    """对外暴露的 pending 探测入口。"""
    return await _check_pending(session_id)


async def _finalize_stream(session, query, full_text, session_id):
    """流结束后的收尾：兜底输出、记录消息、发送 sources"""
    graph = workflow.get_graph()
    config = {"configurable": {"thread_id": session_id}}
    state = await graph.aget_state(config)
    values = state.values or {}
    # continue（崩溃恢复）路径不传 query：从 checkpoint state 里取本轮原始问题
    if not query:
        query = values.get("query", "")
    # 非流式节点（search/document）的 response 兜底一次性输出
    if not full_text:
        fallback = values.get("response", "")
        if fallback:
            full_text = fallback
            yield f"data: {json.dumps({'content': fallback}, ensure_ascii=False)}\n\n"
    # 写入侧边栏记录（连同元数据、token 消耗一起持久化）
    req_usage = usage_var.get()
    usage = req_usage.to_dict() if req_usage else None
    if full_text:
        await _record_messages(session, query, full_text, values.get("answer_meta"), usage)
    # 发送回答元数据（结构化输出抽取的结论/风险等级/法条）
    meta = values.get("answer_meta")
    if meta:
        yield f"data: {json.dumps({'meta': meta}, ensure_ascii=False)}\n\n"
    # 发送引用来源
    sources = values.get("sources") or []
    if sources:
        yield f"data: {json.dumps({'sources': sources}, ensure_ascii=False)}\n\n"
    # 发送 token 消耗（本请求内所有 LLM 调用自动归集）
    if usage and usage.get("calls"):
        yield f"data: {json.dumps({'usage': usage}, ensure_ascii=False)}\n\n"


async def stream_legal(
    session: ChatSession, query: str, user_id: str, session_id: str,
    trace_id: str | None = None,
) -> AsyncIterator[str]:
    """法律员工正常对话的 SSE 流。"""
    state = {"full_text": ""}
    ttft_marker: list = []
    started = time.perf_counter()
    try:
        # 先发 session_id，前端新会话需要用它来 resume
        yield f"data: {json.dumps({'session_id': session_id}, ensure_ascii=False)}\n\n"

        async for event in _event_to_sse(
            workflow.astream(query=query, thread_id=session_id, user_id=user_id),
            state, ttft_marker, started, trace_id,
        ):
            yield event

        interrupt_data = await _check_interrupt(session_id)
        if interrupt_data:
            # 提问已发生即落库：否则刷新后这轮输入只剩 resume 轮次的追问，标题也会串
            await _record_user_message(session, query)
            yield f"data: {json.dumps({'interrupt': interrupt_data}, ensure_ascii=False)}\n\n"
            req_usage = usage_var.get()
            if req_usage and req_usage.calls:
                yield f"data: {json.dumps({'usage': req_usage.to_dict()}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        async for event in _finalize_stream(session, query, state["full_text"], session_id):
            yield event
    except AppException as e:
        yield sse_error_event(e.code.value, e.detail, trace_id)
    except Exception:
        logger.exception("[%s] SSE 流式回答失败", trace_id)
        yield sse_error_event("SYS_001", "服务暂时不可用，请稍后重试", trace_id)
    yield "data: [DONE]\n\n"


async def stream_resume(
    session: ChatSession, response: str, session_id: str,
    trace_id: str | None = None,
) -> AsyncIterator[str]:
    """HITL 恢复的 SSE 流。"""
    state = {"full_text": ""}
    ttft_marker: list = []
    started = time.perf_counter()
    try:
        async for event in _event_to_sse(
            workflow.astream_resume(thread_id=session_id, user_response=response),
            state, ttft_marker, started, trace_id,
        ):
            yield event

        interrupt_data = await _check_interrupt(session_id)
        if interrupt_data:
            # 用户的这次回答同样要落库（上下文连续，刷新后不回退成"没说过"）
            await _record_user_message(session, response)
            yield f"data: {json.dumps({'interrupt': interrupt_data}, ensure_ascii=False)}\n\n"
            req_usage = usage_var.get()
            if req_usage and req_usage.calls:
                yield f"data: {json.dumps({'usage': req_usage.to_dict()}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        # 正常结束：追问的回答就是本轮的 user 消息（不再是内部标记 "[resume] …"）
        async for event in _finalize_stream(session, response, state["full_text"], session_id):
            yield event
    except AppException as e:
        yield sse_error_event(e.code.value, e.detail, trace_id)
    except Exception:
        logger.exception("[%s] SSE resume 流式回答失败", trace_id)
        yield sse_error_event("SYS_001", "服务暂时不可用，请稍后重试", trace_id)
    yield "data: [DONE]\n\n"


async def stream_continue(
    session: ChatSession, session_id: str, trace_id: str | None = None,
) -> AsyncIterator[str]:
    """崩溃/断线恢复（durable execution）：从 checkpoint 续跑 pending 节点。"""
    state = {"full_text": ""}
    ttft_marker: list = []
    started = time.perf_counter()
    try:
        async for event in _event_to_sse(
            workflow.astream_continue(thread_id=session_id),
            state, ttft_marker, started, trace_id,
        ):
            yield event

        # 续跑后可能停在新的 interrupt（如检索子图 HITL）
        interrupt_data = await _check_interrupt(session_id)
        if interrupt_data:
            yield f"data: {json.dumps({'interrupt': interrupt_data}, ensure_ascii=False)}\n\n"
            req_usage = usage_var.get()
            if req_usage and req_usage.calls:
                yield f"data: {json.dumps({'usage': req_usage.to_dict()}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            return

        # 正常结束：query 从 checkpoint state 取（本请求没有新输入）
        async for event in _finalize_stream(session, None, state["full_text"], session_id):
            yield event
    except AppException as e:
        yield sse_error_event(e.code.value, e.detail, trace_id)
    except Exception:
        logger.exception("[%s] SSE continue 流式恢复失败", trace_id)
        yield sse_error_event("SYS_001", "服务暂时不可用，请稍后重试", trace_id)
    yield "data: [DONE]\n\n"


async def run_legal(query: str, thread_id: str, user_id: str | None = None) -> dict:
    """法律员工非流式入口（/chat/send）。"""
    return await workflow.run(query=query, thread_id=thread_id, user_id=user_id)
