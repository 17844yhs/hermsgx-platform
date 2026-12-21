"""通用聊天服务层：会话归属 / 消息落库 / Hermes 员工流式回答与记忆注入。

平台级逻辑，不属于任何具体员工；法律图的流式细节留在 employees/legal/api/chat.py。
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator

from shared.exceptions import ChatError, ErrorCode
from shared.llm.usage_tracker import usage_var
from shared.memory.service import format_memories_for_prompt, load_injected_memories
from shared.models.chat import ChatMessageRecord, ChatSession
from shared.models.user import User

logger = logging.getLogger("app.services.chat")


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def ensure_session(
    session_id: str, user_obj: User, employee_id: str = "legal"
) -> ChatSession:
    """确保会话存在并属于当前用户（不存在则创建，按员工归属建）。

    已有会话的归属员工不随请求改写，否则前端切换员工会把历史会话挂到别的员工名下。
    """
    session, _ = await ChatSession.get_or_create(
        session_id=session_id,
        defaults={"user": user_obj, "employee_id": employee_id},
    )
    return session


async def record_messages(session: ChatSession, user_msg: str, assistant_msg: str,
                          meta: dict = None, usage: dict = None) -> None:
    """把一轮对话写入 ChatMessageRecord，供侧边栏 UI 读取。"""
    await asyncio.gather(
        ChatMessageRecord.create(chat_session=session, role="user", content=user_msg),
        ChatMessageRecord.create(chat_session=session, role="assistant",
                                 content=assistant_msg, meta=meta, usage=usage),
    )


async def record_user_message(session: ChatSession, content: str) -> None:
    """HITL 打断时单独落用户输入（没有 assistant 可配对）。"""
    await ChatMessageRecord.create(chat_session=session, role="user", content=content)


async def get_owned_session(session_id: str, user: User) -> ChatSession:
    """获取属于当前用户的会话，不存在或越权则 404。"""
    session = await ChatSession.get_or_none(session_id=session_id)
    if not session or session.user_id != user.id:
        raise ChatError(ErrorCode.CHAT_SESSION_NOT_FOUND)
    return session


async def compose_hermes_prompt(session: ChatSession, query: str,
                                history_limit: int = 8) -> str:
    """Hermes 员工是无状态单轮调用，多轮上下文靠这里拼最近 N 条已落库消息。"""
    rows = await ChatMessageRecord.filter(chat_session=session) \
        .order_by("-created_at").limit(history_limit)
    if not rows:
        return query
    rows.reverse()
    lines = [
        f"{'用户' if r.role == 'user' else '助手'}：{(r.content or '')[:500]}"
        for r in rows
    ]
    return "以下是本次对话的历史，供你理解上下文：\n" + "\n".join(lines) + \
        f"\n\n用户最新问题：{query}"


async def load_employee_prompt(
    user_id: str | None, employee_id: str, base_prompt: str | None
) -> str:
    """Hermes 员工系统人设 + 注入该员工的员工记忆与账号级租户记忆。"""
    prompt = base_prompt or ""
    memories = await load_injected_memories(user_id, employee_id)
    block = format_memories_for_prompt(memories)
    if block:
        prompt += ("\n\n" if prompt else "") + (
            "## 用户背景（用户主动提供的长期信息，跨会话有效）\n"
            f"{block}\n"
            "回答时主动利用这些背景，不要向用户重复询问其中已明确的事实；"
            "若用户当前消息与背景冲突（如变更了信息），以当前消息为准——背景是候选而非事实。"
        )
    return prompt


async def stream_hermes_employee(
    session: ChatSession, employee: dict, query: str, session_id: str,
    user_id: str | None = None,
) -> AsyncIterator[str]:
    """非法律员工（Hermes 底座）的 SSE 流：stage → content×N → 落库 → [DONE]。"""
    from employees.nova import ask_stream

    name = employee.get("name", "数字员工")
    yield sse({"session_id": session_id})
    yield sse({"stage": {"stage": "thinking", "status": "running",
                         "text": f"{name} 正在处理"}})

    prompt = await compose_hermes_prompt(session, query)
    system_prompt = await load_employee_prompt(
        user_id or str(session.user_id), employee["id"], employee.get("system_prompt")
    )
    full_text = ""
    async for delta in ask_stream(prompt, system_prompt=system_prompt):
        full_text += delta
        yield sse({"content": delta})

    yield sse({"stage": {"stage": "thinking", "status": "done", "text": "已完成"}})

    if full_text:
        req_usage = usage_var.get()
        await record_messages(
            session, query, full_text,
            usage=req_usage.to_dict() if (req_usage and req_usage.calls) else None,
        )

    yield "data: [DONE]\n\n"
