"""GraphClaw 能力目录 API：技能连接器 + 自动化任务（阶段 1：前端 mock 接真库）。

阶段 1 只做持久化 CRUD（含自动化执行历史查询），不真正调度 cron
（调度复用 Hermes cron 留到阶段 3）。所有端点要求登录；非法 UUID 统一翻译成 404 而不是 500。
"""
import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from tortoise.exceptions import ValidationError

from shared.dependencies import get_current_user
from shared.exceptions import ErrorCode, GraphClawError
from shared.models.graphclaw import GraphClawSkill, GraphClawTask, GraphClawTaskRun

logger = logging.getLogger("app.error")

router = APIRouter()

SkillType = Literal["Skill", "MCP", "Tool", "Plugin"]
Scope = Literal["local", "remote"]


# ── 请求模型 ──────────────────────────────────────────────
class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: SkillType
    scope: Scope | None = None
    desc: str = ""
    enabled: bool = False


class SkillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: SkillType | None = None
    scope: Scope | None = None
    desc: str | None = None
    enabled: bool | None = None


class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    schedule: str = Field(default="每天 09:00", max_length=64)
    instruction: str = Field(min_length=1)
    enabled: bool = True


class TaskUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    schedule: str | None = Field(default=None, max_length=64)
    instruction: str | None = Field(default=None, min_length=1)
    enabled: bool | None = None


def _parse_uuid(raw: str) -> UUID:
    """path 参数用 str 接收：非法 UUID 走 404 语义，而不是 FastAPI 默认 422。"""
    try:
        return UUID(raw)
    except (ValueError, TypeError, AttributeError):
        raise GraphClawError(ErrorCode.GRAPHCLAW_NOT_FOUND) from None


async def _get_or_404(model, raw_id: str):
    obj_id = _parse_uuid(raw_id)
    try:
        obj = await model.get_or_none(id=obj_id)
    except (ValidationError, ValueError, TypeError):
        obj = None
    if obj is None:
        raise GraphClawError(ErrorCode.GRAPHCLAW_NOT_FOUND)
    return obj


# ── 技能连接器 ────────────────────────────────────────────
@router.get("/skills")
async def list_skills(user=Depends(get_current_user)):
    skills = await GraphClawSkill.all()
    return {"skills": [s.to_dict() for s in skills], "total": len(skills)}


@router.post("/skills")
async def create_skill(payload: SkillCreate, user=Depends(get_current_user)):
    skill = await GraphClawSkill.create(**payload.model_dump())
    return skill.to_dict()


@router.patch("/skills/{skill_id}")
async def update_skill(
    skill_id: str, payload: SkillUpdate, user=Depends(get_current_user)
):
    skill = await _get_or_404(GraphClawSkill, skill_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(skill, field, value)
    await skill.save()
    return skill.to_dict()


@router.delete("/skills/{skill_id}")
async def delete_skill(skill_id: str, user=Depends(get_current_user)):
    skill = await _get_or_404(GraphClawSkill, skill_id)
    await skill.delete()
    return {"deleted": True, "id": str(skill.id)}


# ── 自动化任务 ──────────────────────────────────────────────
@router.get("/tasks")
async def list_tasks(user=Depends(get_current_user)):
    tasks = await GraphClawTask.all()
    return {"tasks": [t.to_dict() for t in tasks], "total": len(tasks)}


@router.get("/tasks/{task_id}/history")
async def list_task_history(task_id: str, user=Depends(get_current_user)):
    """某个自动化任务的执行历史（按执行时间倒序，最多 50 条）。"""
    task = await _get_or_404(GraphClawTask, task_id)
    runs = await GraphClawTaskRun.filter(task=task).order_by("-executed_at").limit(50)
    return {"history": [r.to_dict() for r in runs], "total": len(runs)}


@router.post("/tasks")
async def create_task(payload: TaskCreate, user=Depends(get_current_user)):
    data = payload.model_dump()
    data["next_run"] = "已排期" if data["enabled"] else "—"
    data["last_result"] = "pending"
    task = await GraphClawTask.create(**data)
    return task.to_dict()


@router.patch("/tasks/{task_id}")
async def update_task(
    task_id: str, payload: TaskUpdate, user=Depends(get_current_user)
):
    task = await _get_or_404(GraphClawTask, task_id)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(task, field, value)
    # 启停时同步展示字段（与前端 mock 的交互一致）
    if data.get("enabled") is True and task.next_run == "—":
        task.next_run = "已排期"
    elif data.get("enabled") is False:
        task.next_run = "—"
    await task.save()
    return task.to_dict()


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, user=Depends(get_current_user)):
    task = await _get_or_404(GraphClawTask, task_id)
    await task.delete()
    return {"deleted": True, "id": str(task.id)}
