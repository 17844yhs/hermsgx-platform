"""通用聊天 API — SSE 流式输出 + HITL interrupt/resume + 会话管理。

按 employee_id 分流：legal 走法律图（employees/legal/api/chat.py），
其余员工（工作台数字员工）走 Hermes 底座（app/services/chat.py）。
"""
import uuid
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from tortoise import Tortoise
from tortoise.transactions import in_transaction

from app.services.audit import record_audit
from app.services.chat import (
    ensure_session,
    get_owned_session,
    record_messages,
    stream_hermes_employee,
)
from app.services.employees import resolve_employee
from shared.dependencies import get_current_user
from shared.exceptions import AppException, ChatError, ErrorCode, sse_error_event
from shared.llm.usage_tracker import usage_var
from shared.models.chat import ChatMessageRecord, ChatSession
from shared.models.user import User

logger = logging.getLogger("app.api.chat")

router = APIRouter()


class ChatMessage(BaseModel):
    """聊天消息"""
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: Optional[str] = None
    # 归属员工：内置 legal/nova 或自建员工 UUID。缺省 legal 兼容旧客户端
    employee_id: Optional[str] = None


class ResumeRequest(BaseModel):
    """恢复被打断的图执行"""
    session_id: str
    response: str = Field(min_length=1, max_length=2000)


class ContinueRequest(BaseModel):
    """崩溃/断线恢复：从 checkpoint 续跑 pending 节点（无需新输入）"""
    session_id: str


class SessionUpdate(BaseModel):
    """会话重命名 / 置顶（title 传空串表示恢复自动标题）"""
    title: Optional[str] = Field(default=None, max_length=100)
    pinned: Optional[bool] = None


class ChatResponse(BaseModel):
    """聊天响应"""
    response: str
    intent: str
    sources: List[dict]
    session_id: str


@router.post("/send", response_model=ChatResponse)
async def send_message(request: ChatRequest, user: User = Depends(get_current_user)):
    """发送消息（非流式，法律图入口）"""
    from employees.legal.api import chat as legal_chat

    session_id = request.session_id or str(uuid.uuid4())
    session = await ensure_session(session_id, user)
    result = await legal_chat.run_legal(
        query=request.message, thread_id=session_id, user_id=str(user.id)
    )

    req_usage = usage_var.get()
    await record_messages(
        session, request.message, result["response"],
        usage=req_usage.to_dict() if req_usage else None,
    )

    return ChatResponse(
        response=result["response"],
        intent=result.get("intent", ""),
        sources=result.get("sources", []),
        session_id=session_id,
    )


@router.post("/stream")
async def stream_message(
    request: ChatRequest, user: User = Depends(get_current_user),
    http_request: Request = None,
):
    """发送消息（流式响应 + interrupt 检测），按员工类型分流。"""
    session_id = request.session_id or str(uuid.uuid4())
    employee = await resolve_employee(user, request.employee_id)
    session = await ensure_session(session_id, user, employee["id"])
    query = request.message
    trace_id = http_request.state.trace_id if http_request else None

    async def generate():
        # 非 legal 员工：Hermes 底座（工作台数字员工，无图、无 HITL）
        if employee["id"] != "legal":
            try:
                async for event in stream_hermes_employee(
                    session, employee, query, session_id, str(user.id)
                ):
                    yield event
            except AppException as e:
                yield sse_error_event(e.code.value, e.detail, trace_id)
            except Exception:
                logger.exception("[%s] Hermes 员工流式回答失败", trace_id)
                yield sse_error_event("SYS_001", "服务暂时不可用，请稍后重试", trace_id)
                yield "data: [DONE]\n\n"
            return

        from employees.legal.api import chat as legal_chat

        async for event in legal_chat.stream_legal(
            session, query, str(user.id), session_id, trace_id
        ):
            yield event

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/resume")
async def resume_interrupted(
    request: ResumeRequest, user: User = Depends(get_current_user),
    http_request: Request = None,
):
    """恢复被 interrupt 打断的法律图执行（流式响应）。"""
    from employees.legal.api import chat as legal_chat

    session = await ensure_session(request.session_id, user)
    trace_id = http_request.state.trace_id if http_request else None

    async def generate():
        async for event in legal_chat.stream_resume(
            session, request.response, request.session_id, trace_id
        ):
            yield event

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/continue")
async def continue_interrupted(
    request: ContinueRequest, user: User = Depends(get_current_user),
    http_request: Request = None,
):
    """崩溃/断线恢复（durable execution）：从 checkpoint 续跑 pending 节点。"""
    from employees.legal.api import chat as legal_chat

    session = await get_owned_session(request.session_id, user)
    trace_id = http_request.state.trace_id if http_request else None
    pending = await legal_chat.check_pending(request.session_id)
    if not pending["pending"] or pending["interrupted"]:
        # 无东西可续（图已结束）或属于 HITL 场景（走 /resume）——都拒绝
        raise ChatError(ErrorCode.CHAT_NOT_PENDING)

    async def generate():
        async for event in legal_chat.stream_continue(
            session, request.session_id, trace_id
        ):
            yield event

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/sessions/{session_id}/pending")
async def check_session_pending(session_id: str, user: User = Depends(get_current_user)):
    """探测会话是否有待恢复的图执行（前端决定是否显示「继续生成」按钮）。"""
    from employees.legal.api import chat as legal_chat

    await get_owned_session(session_id, user)
    return await legal_chat.check_pending(session_id)


#  会话管理 
@router.get("/sessions")
async def list_sessions(
    user: User = Depends(get_current_user),
    employee_id: Optional[str] = None,
):
    """获取当前用户的会话列表（可按员工过滤：左栏按员工分组的会话列表）"""
    qs = ChatSession.filter(user=user)
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    sessions = await qs.order_by("-pinned", "-created_at").limit(50)
    session_ids = [s.id for s in sessions]
    first_rows = await Tortoise.get_connection("default").execute_query_dict(
        "SELECT DISTINCT ON (chat_session_id) chat_session_id, content "
        "FROM chat_messages WHERE role = 'user' AND chat_session_id = ANY($1::int[]) "
        "ORDER BY chat_session_id, created_at",
        [session_ids],
    )
    first_map = {r["chat_session_id"]: r["content"] for r in first_rows}
    result = []
    for s in sessions:
        first_content = first_map.get(s.id)
        custom_title = (s.title or "").strip()
        result.append({
            "session_id": s.session_id,
            "title": custom_title or (first_content[:30] if first_content else "新对话"),
            "custom_title": custom_title,
            "employee_id": s.employee_id,
            "pinned": bool(s.pinned),
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })
    return {"sessions": result}


@router.patch("/sessions/{session_id}")
async def update_session(
    session_id: str, payload: SessionUpdate, user: User = Depends(get_current_user)
):
    """重命名或置顶会话（只允许改自己的会话）。"""
    session = await get_owned_session(session_id, user)
    fields: list[str] = []
    if payload.title is not None:
        session.title = payload.title.strip()[:100]
        fields.append("title")
    if payload.pinned is not None:
        session.pinned = payload.pinned
        fields.append("pinned")
    if fields:
        await session.save(update_fields=fields)
    first = await ChatMessageRecord.filter(chat_session_id=session.id).order_by("created_at").first()
    custom_title = (session.title or "").strip()
    return {
        "session_id": session.session_id,
        "title": custom_title or (first.content[:30] if first else "新对话"),
        "custom_title": custom_title,
        "employee_id": session.employee_id,
        "pinned": bool(session.pinned),
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }


@router.get("/sessions/{session_id}/messages")
async def get_session_messages(session_id: str, user: User = Depends(get_current_user), limit: int = 50):
    session = await get_owned_session(session_id, user)
    limit = max(1, min(limit, 200))
    messages = await ChatMessageRecord.filter(chat_session=session).order_by("-created_at").limit(limit)
    messages.reverse()
    return {"messages": [
        {"role": m.role, "content": m.content, "meta": m.meta, "usage": m.usage}
        for m in messages
    ]}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, user: User = Depends(get_current_user)):
    session = await get_owned_session(session_id, user)
    session_pk = session.id
    employee_id = session.employee_id
    first = await ChatMessageRecord.filter(chat_session_id=session_pk).order_by("created_at").first()
    title = first.content[:30] if first else "新对话"
    async with in_transaction():
        message_count = await ChatMessageRecord.filter(chat_session_id=session_pk).count()
        await ChatMessageRecord.filter(chat_session_id=session_pk).delete()
        await session.delete()
        await record_audit(
            user,
            action="session.delete",
            target_type="session",
            target_id=session_id,
            target_name=title,
            detail={"employee_id": employee_id, "deleted_messages": message_count},
        )
    return {"message": "Session deleted"}
