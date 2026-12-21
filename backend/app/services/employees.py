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
        "emoji": "⚖️",
        "skills": ["法律检索 MCP", "文档生成 Skill"],
        "builtin": True,
        "custom": True,
        "entry": "/legal",
        "engine": ENGINE_LANGGRAPH,
    },
}

# 默认/兜底员工：没有自建员工时的落点（也是未传 employee_id 的旧客户端行为）
DEFAULT_EMPLOYEE_ID = "legal"


def _builtin_list() -> list[dict[str, Any]]:
    return [dict(v) for v in _BUILTIN_META.values()]


def _build_system_prompt(name: str, desc: str, skills: list[str]) -> str:
    """由名称/职责/技能拼出人设：技能决定员工能干什么，人设把这点说清楚。"""
    skill_text = "、".join(skills) if skills else "通用对话"
    return (
        f"你是 Hermesgx 平台上的数字员工「{name}」。\n"
        f"职责：{desc or '完成用户交办的任务'}。\n"
        f"已装配能力：{skill_text}。\n"
        "请围绕职责与这些能力回答；能力范围之外的问题，明确说明并给出可行建议。\n"
        "回答简洁、准确、可执行；不确定时不要编造。"
    )


async def list_employees(user: User) -> list[dict[str, Any]]:
    """全量员工：定制化员工在前，数字员工在后。

    前端按 `custom` 分流：工作台 / 员工库只列数字员工（custom=False），
    记忆中心仍按全量分组（定制化员工的记忆也要能看到）。
    """
    rows = await PlatformEmployee.filter(user=user).order_by("created_at")
    return _builtin_list() + [r.to_dict() for r in rows]


async def create_employee(
    user: User, *, name: str, desc: str, emoji: str, skills: list[str]
) -> dict[str, Any]:
    employee = await PlatformEmployee.create(
        user=user,
        name=name,
        desc=desc,
        emoji=emoji or "🤖",
        skills=skills,
        system_prompt=_build_system_prompt(name, desc, skills),
    )
    return employee.to_dict()


async def delete_employee(user: User, employee_id: str) -> None:
    """只允许删自建的数字员工；定制化员工是代码注册的能力，删了会 404 路由。"""
    if employee_id in _BUILTIN_META:
        raise PermissionError("定制化员工不可删除")
    row = await PlatformEmployee.get_or_none(id=employee_id, user=user)
    if not row:
        raise LookupError("员工不存在")
    await row.delete()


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
                "system_prompt": row.system_prompt
                or _build_system_prompt(row.name, row.desc, row.skills or []),
                "builtin": False,
                "engine": ENGINE_HERMES,
            }
        logger.warning("未知员工 %r，回落到默认员工 %s", employee_id, DEFAULT_EMPLOYEE_ID)
        employee_id = DEFAULT_EMPLOYEE_ID

    # 内置员工（仅法律员工）：图编排，system_prompt 不参与
    return {**_BUILTIN_META[employee_id], "system_prompt": ""}
