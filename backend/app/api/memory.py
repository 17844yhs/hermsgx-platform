"""记忆中心 API（平台通用，服务对象 = 工作台全部数字员工）。

分层口径（都以「当前登录账号」为主体）：
- 员工记忆：某个员工分别记住了关于「我」的什么。
  namespace = ("employee_memories", user_id, employee_id)——同一用户在不同员工下各有一份，
  互不可见。用户手动维护，非自动抽取。
  注入在请求时现查现用（app/services/chat.py: load_employee_prompt），不进 checkpoint。
- 短期记忆：某段会话的近期消息（工作台员工无图状态，回落已落库消息），只读。
- 租户记忆：当前登录账号（租户）级别的通用记忆，跨员工共享。
  namespace = ("tenant_memories", user_id)：当前没有独立租户模型，
  一个登录账号即一个租户，按 user_id 隔离可避免不同账号互相看到记忆。

法律员工「我的背景」是独立的一套旧单层记忆，见 employees/legal/api/memory.py。
"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from shared.config import settings
from shared.dependencies import get_current_user
from shared.memory import service as memory_service
from shared.memory.service import MemoryLimitExceeded
from shared.models.chat import ChatMessageRecord, ChatSession
from shared.models.user import User

logger = logging.getLogger("app.api.memory")

router = APIRouter()


class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=settings.USER_MEMORY_MAX_CHARS,
                         description="记忆内容，如'本人在深圳一家互联网公司工作，月工资1万'")
    tag: str = Field(default="背景", max_length=20, description="分类标签：背景/偏好/案件")


class MemoryUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=1,
                                max_length=settings.USER_MEMORY_MAX_CHARS,
                                description="新的记忆内容；不传则只改标签")
    tag: str | None = Field(default=None, max_length=20, description="分类标签")


def _check_update(body: MemoryUpdate) -> None:
    """至少改一项；内容不能只有空白。"""
    if body.content is None and body.tag is None:
        raise HTTPException(status_code=400, detail="至少提供 content 或 tag")
    if body.content is not None and not body.content.strip():
        raise HTTPException(status_code=400, detail="记忆内容不能为空")


def _created_by(user: User) -> str:
    return user.nickname or user.username or ""


# ── 员工记忆（按员工分组，每个员工一份） ──
@router.get("/employees", summary="按员工列出 TA 记住的关于我的事")
async def list_employee_memories(
    ids: str = Query(default="", description="员工 id，逗号分隔；按传入顺序返回"),
    user: User = Depends(get_current_user),
):
    employee_ids = [x.strip() for x in ids.split(",") if x.strip()]
    groups = []
    for employee_id in employee_ids:
        try:
            items = await memory_service.read_items(
                memory_service.employee_ns(user.id, employee_id)
            )
        except Exception:
            logger.warning("员工记忆读取失败: %s", employee_id, exc_info=True)
            items = []
        groups.append({"employee_id": employee_id, "items": items})
    return {"groups": groups}


@router.get("/employee/{employee_id}", summary="某个员工记住的关于我的事")
async def list_one_employee_memories(
    employee_id: str, user: User = Depends(get_current_user)
):
    return {"items": await memory_service.read_items(
        memory_service.employee_ns(user.id, employee_id)
    )}


@router.post("/employee/{employee_id}", status_code=status.HTTP_201_CREATED,
             summary="给某个员工补一条记忆")
async def add_employee_memory(
    employee_id: str, body: MemoryCreate, user: User = Depends(get_current_user)
):
    try:
        key = await memory_service.add_item(
            memory_service.employee_ns(user.id, employee_id),
            body.content, body.tag, _created_by(user),
        )
    except MemoryLimitExceeded:
        raise HTTPException(
            status_code=400,
            detail=f"每位员工最多保留 {settings.USER_MEMORY_MAX_COUNT} 条记忆，请先删除部分条目",
        ) from None
    return {"key": key}


@router.patch("/employee/{employee_id}/{key}", summary="编辑某个员工的一条记忆")
async def update_employee_memory(
    employee_id: str, key: str, body: MemoryUpdate, user: User = Depends(get_current_user)
):
    _check_update(body)
    item = await memory_service.update_item(
        memory_service.employee_ns(user.id, employee_id),
        key, content=body.content, tag=body.tag,
    )
    if item is None:
        raise HTTPException(status_code=404, detail="记忆不存在")
    return item


@router.delete("/employee/{employee_id}/{key}", summary="删除某个员工的一条记忆")
async def delete_employee_memory(
    employee_id: str, key: str, user: User = Depends(get_current_user)
):
    await memory_service.delete_item(
        memory_service.employee_ns(user.id, employee_id), key
    )
    return {"ok": True}


# ── 租户记忆（当前账号级别：跨员工共享，不属于某个员工） ──
@router.get("/tenant", summary="列出当前账号的租户记忆")
async def list_tenant_memories(user: User = Depends(get_current_user)):
    return {"items": await memory_service.read_items(memory_service.tenant_ns(user.id))}


@router.post("/tenant", status_code=status.HTTP_201_CREATED, summary="添加一条租户记忆")
async def add_tenant_memory(body: MemoryCreate, user: User = Depends(get_current_user)):
    try:
        key = await memory_service.add_item(
            memory_service.tenant_ns(user.id),
            body.content, body.tag, _created_by(user),
        )
    except MemoryLimitExceeded:
        raise HTTPException(
            status_code=400,
            detail=f"租户记忆最多保留 {settings.USER_MEMORY_MAX_COUNT} 条，请先删除部分条目",
        ) from None
    return {"key": key}


@router.patch("/tenant/{key}", summary="编辑一条租户记忆")
async def update_tenant_memory(
    key: str, body: MemoryUpdate, user: User = Depends(get_current_user)
):
    _check_update(body)
    item = await memory_service.update_item(
        memory_service.tenant_ns(user.id), key, content=body.content, tag=body.tag
    )
    if item is None:
        raise HTTPException(status_code=404, detail="记忆不存在")
    return item


@router.delete("/tenant/{key}", summary="删除一条租户记忆")
async def delete_tenant_memory(key: str, user: User = Depends(get_current_user)):
    await memory_service.delete_item(memory_service.tenant_ns(user.id), key)
    return {"ok": True}


# ── 短期记忆（会话工作记忆，只读） ──
_RECENT_LIMIT = 6
_RECENT_CHARS = 220


def _clip(text: str, limit: int = _RECENT_CHARS) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + "…"


@router.get("/short-term", summary="查看工作台会话的短期记忆（最近轮次）")
async def get_short_term_memory(
    session_id: str | None = None,
    user: User = Depends(get_current_user),
):
    """短期记忆 = 会话的近期消息（只读）。

    缺省取当前用户最近一个工作台员工的会话；不含法律员工（法律记忆是独立的一套）。
    """
    if session_id:
        session = await ChatSession.get_or_none(session_id=session_id)
        if not session or session.user_id != user.id:
            raise HTTPException(status_code=404, detail="会话不存在")
    else:
        session = (
            await ChatSession.filter(user=user)
            .exclude(employee_id="legal")
            .order_by("-created_at")
            .first()
        )

    if not session:
        return {
            "session_id": None, "title": "", "employee_id": None,
            "summary": "", "case_brief": "", "intent": "",
            "recent": [], "pending": False, "turns": 0,
        }

    rows = await ChatMessageRecord.filter(chat_session=session) \
        .order_by("-created_at").limit(_RECENT_LIMIT)
    rows.reverse()
    recent = [{"role": r.role, "content": _clip(r.content)} for r in rows]
    title = next((r.content[:30] for r in rows if r.role == "user"), "新对话")
    return {
        "session_id": session.session_id,
        "title": title,
        "employee_id": session.employee_id,
        "summary": "",
        "case_brief": "",
        "intent": "",
        "recent": recent,
        "pending": False,
        "turns": len(rows),
    }
