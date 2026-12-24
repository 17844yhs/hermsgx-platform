"""员工 API：数字员工（自建，Hermes 底座）+ 定制化员工（法律，代码开发）。

员工是会话的一级归属：前端左栏按员工列会话，每个新对话 = 该员工的一个新实例。
定制化员工（`custom=true`）只进员工名册，点进去是它自己的界面（法律助手 /legal）。
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.services import employees as employee_service
from shared.dependencies import get_current_user
from shared.exceptions import AppException, ErrorCode
from shared.models.user import User

logger = logging.getLogger("app.employees")

router = APIRouter()


class EmployeeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    desc: str = Field(default="", max_length=200)
    emoji: str = Field(default="🤖", max_length=8)
    skills: List[str] = Field(default_factory=list)
    system_prompt: str = Field(default="", max_length=8000)
    # 复制员工时一并带上；普通新建留空即可
    quick_prompts: List[str] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    desc: Optional[str] = Field(default=None, max_length=200)
    emoji: Optional[str] = Field(default=None, max_length=8)
    system_prompt: Optional[str] = Field(default=None, max_length=8000)
    quick_prompts: Optional[List[str]] = Field(default=None)


@router.get("")
async def list_employees(user: User = Depends(get_current_user)):
    """全量员工：定制化在前、数字员工在后（含技能装配，前端用来渲染能力 chips）。"""
    items = await employee_service.list_employees(user)
    return {"employees": items, "total": len(items)}


@router.post("")
async def create_employee(payload: EmployeeCreate, user: User = Depends(get_current_user)):
    """新建数字员工：名称 + 职责 + 头像；系统提示词在「员工详情」里单独配置。"""
    employee = await employee_service.create_employee(
        user,
        name=payload.name.strip(),
        desc=payload.desc.strip(),
        emoji=payload.emoji.strip() or "🤖",
        skills=[s for s in payload.skills if s],
        system_prompt=payload.system_prompt,
        quick_prompts=payload.quick_prompts,
    )
    return employee


@router.get("/{employee_id}")
async def get_employee(employee_id: str, user: User = Depends(get_current_user)):
    """员工详情（含系统提示词与快捷问题）。"""
    try:
        return await employee_service.get_employee(user, employee_id)
    except PermissionError:
        raise AppException(ErrorCode.EMPLOYEE_BUILTIN_READONLY, detail="定制化员工不可编辑") from None
    except LookupError:
        raise AppException(ErrorCode.EMPLOYEE_NOT_FOUND) from None


@router.patch("/{employee_id}")
async def update_employee(
    employee_id: str, payload: EmployeeUpdate, user: User = Depends(get_current_user)
):
    """更新数字员工基础信息、系统提示词与快捷问题。"""
    try:
        return await employee_service.update_employee(
            user,
            employee_id,
            name=payload.name,
            desc=payload.desc,
            emoji=payload.emoji,
            system_prompt=payload.system_prompt,
            quick_prompts=payload.quick_prompts,
        )
    except PermissionError:
        raise AppException(ErrorCode.EMPLOYEE_BUILTIN_READONLY, detail="定制化员工不可编辑") from None
    except LookupError:
        raise AppException(ErrorCode.EMPLOYEE_NOT_FOUND) from None
    except ValueError as exc:
        raise AppException(ErrorCode.SYS_VALIDATION, detail=str(exc)) from exc


@router.delete("/{employee_id}")
async def delete_employee(employee_id: str, user: User = Depends(get_current_user)):
    """删除数字员工（定制化员工是代码注册的能力，不可删）。"""
    try:
        await employee_service.delete_employee(user, employee_id)
    except PermissionError:
        raise AppException(ErrorCode.EMPLOYEE_BUILTIN_READONLY) from None
    except LookupError:
        raise AppException(ErrorCode.EMPLOYEE_NOT_FOUND) from None
    return {"message": "Employee deleted"}
