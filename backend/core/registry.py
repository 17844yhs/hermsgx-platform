"""EmployeeRegistry 员工注册表（阶段 2 实现）

员工 = {id, name, description, system_prompt, enabled_toolsets, handler}
  - Nova      → **Hermes 底座**（AIAgent 实例，阻塞 ask()，需 to_thread 包装）；
                对外不作为一个「员工」暴露：用户新建员工时装配的技能都跑在这上面
  - 法律助手  → LangGraph adapter（astream_events → 统一事件流），唯一内置员工

对外名册以 `app/services/employees.py` 为准（内置法律员工 + 用户新建员工）。

依赖单向（路线图 4.4）：core 不 import apps/；对 employees 仅在
default_registry() 内延迟导入，保证 core 可独立导入与单测。
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Employee:
    """平台员工档案：调度层按 id 路由，handler 是统一的对话入口。"""

    id: str  # 唯一标识（路由用）：nova / legal
    name: str  # 展示名
    description: str = ""  # 一句话职责
    system_prompt: str | None = None  # Nova 用（Hermes ephemeral_system_prompt）
    enabled_toolsets: list[str] = field(default_factory=list)  # Nova 用
    # 对话处理器：流式员工返回 AsyncIterator[dict]；一次性员工返回 str。
    # 签名约定：handler(message, thread_id, user_id)
    handler: Callable[..., Any] | None = None


class EmployeeRegistry:
    """员工注册表：注册/查询/枚举。

    注册发生在应用装配期（default_registry），运行期只读；
    FastAPI 单进程契约下无需加锁。
    """

    def __init__(self) -> None:
        self._employees: dict[str, Employee] = {}

    def register(self, employee: Employee) -> None:
        if employee.id in self._employees:
            raise ValueError(f"员工 id 重复: {employee.id}")
        self._employees[employee.id] = employee

    def get(self, employee_id: str) -> Employee:
        try:
            return self._employees[employee_id]
        except KeyError:
            raise KeyError(f"未注册的员工: {employee_id!r}") from None

    def list(self) -> list[Employee]:
        """按注册顺序返回全部员工（员工名册接口的数据源）。"""
        return list(self._employees.values())

    def __contains__(self, employee_id: object) -> bool:
        return employee_id in self._employees

    def __len__(self) -> int:
        return len(self._employees)


async def _nova_handler(
    message: str, thread_id: str | None = None, user_id: str | None = None
) -> str:
    """Nova 统一入口：Hermes chat() 是阻塞调用，按官方线程安全要求
    （每线程/任务一个实例）在 nova.ask 内部新建实例，这里扔线程池。"""
    from employees.nova import ask

    return await asyncio.to_thread(ask, message)


def default_registry() -> EmployeeRegistry:
    """内置员工装配：法律助手（LangGraph）+ Nova（Hermes）。

    延迟导入员工模块——core 不在 import 期依赖 employees，
    员工实现缺席时（如纯平台单测）注册表仍可独立构造。
    """
    registry = EmployeeRegistry()

    from employees.legal import adapter as legal_adapter

    registry.register(
        Employee(
            id="legal",
            name="法律助手",
            description="LangGraph 编排的法律咨询员工（质检门控 + 人审闭环）",
            handler=legal_adapter.legal_stream,
        )
    )
    registry.register(
        Employee(
            id="nova",
            name="Nova",
            description="Hermes AIAgent 通用数字员工（信息查询/文本处理/代码与文件操作）",
            handler=_nova_handler,
        )
    )
    return registry
