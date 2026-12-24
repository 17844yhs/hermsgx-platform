"""员工服务层：数字员工（技能装配，落库）+ 定制化员工（代码注册）的统一视图。

设计要点：
- **Hermes 不是员工，是所有新建员工的底座**（Agent 内核）：员工由用户「新建员工」
  时用技能组合装配出来，执行时跑在 Hermes 上，人设由名称/职责/技能生成。
- **法律员工是定制化员工**：LangGraph 图编排（意图/HITL/检索/质量门控），不是
  Hermes 底座，所以单独注册、不可删除；它不进工作台的数字员工列表，入口在员工名册，
  点进去是法律助手界面（/legal）。
- 对话路由只认 employee_id：`legal` 走图，其余（数字员工）走 Hermes。
"""
from __future__ import annotations

import logging
from typing import Any

from tortoise.transactions import in_transaction

from app.services.audit import record_audit
from shared.models.chat import ChatMessageRecord, ChatSession
from shared.models.employee import PlatformEmployee
from shared.models.user import User

logger = logging.getLogger(__name__)

# 底座标识：给前端展示「Hermes 底座」徽标用
ENGINE_HERMES = "hermes"
ENGINE_LANGGRAPH = "langgraph"

# 定制化员工元数据（仅法律员工：图编排，不是 Hermes 底座）
# custom=True 表示「代码开发的定制化员工」：进员工名册（/agents），不进工作台的
# 数字员工列表；entry 是它自己的界面入口（法律助手：咨询 + 案例检索 + 文书生成）。
_BUILTIN_META: dict[str, dict[str, Any]] = {
    "legal": {
        "id": "legal",
        "name": "法律员工",
        # 一句话说人话：不用"HITL / MCP"这类内部术语，也不堆分隔符
        "desc": "法律咨询、案例检索与文书起草，关键信息会先向你确认",
        # 短码 @legal → 前端 /avatars/legal.webp（定制化员工专属去水印头像）
        "emoji": "@legal",
        "skills": ["法律检索 MCP", "文档生成 Skill"],
        "builtin": True,
        "custom": True,
        "entry": "/legal",
        "engine": ENGINE_LANGGRAPH,
    },
}

# 默认/兜底员工：没有自建员工时的落点（也是未传 employee_id 的旧客户端行为）
DEFAULT_EMPLOYEE_ID = "legal"

# 空态快捷问题（员工详情里自行配置）上限
MAX_QUICK_PROMPTS = 6
MAX_QUICK_PROMPT_LENGTH = 60


def _normalize_quick_prompts(items: list[str]) -> list[str]:
    """去空白、去空项、去重并校验条数/单条长度。"""
    cleaned: list[str] = []
    for raw in items:
        text = str(raw or "").strip()
        if not text:
            continue
        if len(text) > MAX_QUICK_PROMPT_LENGTH:
            raise ValueError(f"单条快捷问题不能超过 {MAX_QUICK_PROMPT_LENGTH} 字")
        if text not in cleaned:
            cleaned.append(text)
    if len(cleaned) > MAX_QUICK_PROMPTS:
        raise ValueError(f"快捷问题最多 {MAX_QUICK_PROMPTS} 条")
    return cleaned


def _builtin_list() -> list[dict[str, Any]]:
    return [dict(v) for v in _BUILTIN_META.values()]


async def list_employees(user: User) -> list[dict[str, Any]]:
    """全量员工：定制化员工在前，数字员工在后。

    前端按 `custom` 分流：工作台 / 员工库只列数字员工（custom=False），
    记忆中心仍按全量分组（定制化员工的记忆也要能看到）。
    """
    rows = await PlatformEmployee.filter(user=user).order_by("created_at")
    return _builtin_list() + [r.to_dict() for r in rows]


async def get_employee(user: User, employee_id: str) -> dict[str, Any]:
    """员工详情：只暴露数字员工（定制化员工请走员工名册）。"""
    if employee_id in _BUILTIN_META:
        raise PermissionError("定制化员工不可编辑")
    row = await PlatformEmployee.get_or_none(id=employee_id, user=user)
    if not row:
        raise LookupError("员工不存在")
    return row.to_dict()


async def create_employee(
    user: User,
    *,
    name: str,
    desc: str,
    emoji: str,
    skills: list[str],
    system_prompt: str = "",
    quick_prompts: list[str] | None = None,
) -> dict[str, Any]:
    """新建数字员工：只存基础信息，系统提示词由用户在「员工详情」里单独配置。

    不再根据名称/职责/技能自动拼人设塞进提示词；提示词为空时走 Hermes 默认通用人设。
    quick_prompts 用于「复制员工」时保留原员工的快捷问题。
    """
    employee = await PlatformEmployee.create(
        user=user,
        name=name,
        desc=desc,
        emoji=emoji or "🤖",
        skills=skills,
        system_prompt=(system_prompt or "").strip(),
        quick_prompts=_normalize_quick_prompts(quick_prompts or []),
    )
    return employee.to_dict()


async def update_employee(
    user: User,
    employee_id: str,
    *,
    name: str | None = None,
    desc: str | None = None,
    emoji: str | None = None,
    system_prompt: str | None = None,
    quick_prompts: list[str] | None = None,
) -> dict[str, Any]:
    """更新数字员工基础信息、系统提示词与快捷问题（只允许改自建员工）。"""
    if employee_id in _BUILTIN_META:
        raise PermissionError("定制化员工不可编辑")
    row = await PlatformEmployee.get_or_none(id=employee_id, user=user)
    if not row:
        raise LookupError("员工不存在")

    fields: list[str] = []
    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("员工名称不能为空")
        row.name = clean_name
        fields.append("name")
    if desc is not None:
        row.desc = desc.strip()
        fields.append("desc")
    if emoji is not None:
        row.emoji = emoji.strip() or "🤖"
        fields.append("emoji")
    if system_prompt is not None:
        row.system_prompt = system_prompt.strip()
        fields.append("system_prompt")
    if quick_prompts is not None:
        row.quick_prompts = _normalize_quick_prompts(quick_prompts)
        fields.append("quick_prompts")

    if fields:
        await row.save(update_fields=fields)
    return row.to_dict()


async def delete_employee(user: User, employee_id: str) -> None:
    """只允许删自建的数字员工；定制化员工是代码注册的能力，删了会 404 路由。

    同一事务内删除员工 + 级联清理其归属的会话与消息 + 写审计日志；
    记忆存在 LangGraph Store（非同一数据库事务），尽力清理、失败不阻断。
    """
    if employee_id in _BUILTIN_META:
        raise PermissionError("定制化员工不可删除")
    row = await PlatformEmployee.get_or_none(id=employee_id, user=user)
    if not row:
        raise LookupError("员工不存在")

    emp_id = str(row.id)
    emp_name = row.name
    skills = row.skills or []

    async with in_transaction():
        sessions = await ChatSession.filter(user=user, employee_id=emp_id)
        session_ids = [s.id for s in sessions]
        message_count = 0
        if session_ids:
            message_count = await ChatMessageRecord.filter(
                chat_session_id__in=session_ids
            ).count()
            await ChatMessageRecord.filter(chat_session_id__in=session_ids).delete()
            await ChatSession.filter(id__in=session_ids).delete()
        await row.delete()
        await record_audit(
            user,
            action="employee.delete",
            target_type="employee",
            target_id=emp_id,
            target_name=emp_name,
            detail={
                "deleted_sessions": len(session_ids),
                "deleted_messages": message_count,
                "skills": skills,
            },
        )

    try:
        from shared.memory.service import delete_employee_memories

        cleared = await delete_employee_memories(user.id, emp_id)
        logger.info("删除员工 %s：已清理记忆 %d 条", emp_id, cleared)
    except Exception:
        logger.warning("删除员工 %s：清理记忆失败（不阻断删除）", emp_id, exc_info=True)


async def resolve_employee(user: User, employee_id: str | None) -> dict[str, Any]:
    """对话路由用：返回 {id, name, desc, system_prompt, builtin, engine}。

    - 显式传合法 id → 用它（`legal` 即法律助手界面的对话）；
    - 未传（旧客户端/旧链接）→ 法律员工，保持历史行为；
    - 传了未知 id（本地缓存的已删员工）→ 回落法律员工，避免直接 500。
    """
    if not employee_id:
        employee_id = DEFAULT_EMPLOYEE_ID

    if employee_id not in _BUILTIN_META:
        row = await PlatformEmployee.get_or_none(id=employee_id, user=user)
        if row:
            return {
                "id": str(row.id),
                "name": row.name,
                "desc": row.desc,
                "system_prompt": row.system_prompt or "",
                "builtin": False,
                "engine": ENGINE_HERMES,
            }
        logger.warning("未知员工 %r，回落到默认员工 %s", employee_id, DEFAULT_EMPLOYEE_ID)
        employee_id = DEFAULT_EMPLOYEE_ID

    # 内置员工（仅法律员工）：图编排，system_prompt 不参与
    return {**_BUILTIN_META[employee_id], "system_prompt": ""}
