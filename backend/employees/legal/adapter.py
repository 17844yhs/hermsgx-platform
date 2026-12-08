"""法律助手适配器：LangGraph astream_events → 平台统一事件流（阶段 2 新增）

设计约束（路线图 5.2）：包在外面，LangGraph 内部零改动。
`workflow.astream` 已把 graph.astream_events 归一化为 stage 事件 dict；
本模块只做员工层统一签名转发：handler(message, thread_id, user_id)。
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any


async def legal_stream(
    message: str, thread_id: str, user_id: str | None = None
) -> AsyncIterator[dict[str, Any]]:
    """统一事件流入口：转发到 LegalMindWorkflow.astream（模块级单例）。"""
    # 延迟导入：图构建较重（checkpoint/store 初始化），不拖慢 core 的导入
    from employees.legal.agents.workflow import workflow

    async for event in workflow.astream(query=message, thread_id=thread_id, user_id=user_id):
        yield event
