"""平台记忆服务（工作台员工记忆 / 租户记忆）——自建 PG 表 platform_memories。

分层口径（以「当前登录账号」为主体）：
- 员工记忆：某个数字员工记住了关于「我」的什么。
  namespace = ("employee_memories", user_id, employee_id)，同一用户在不同员工下各有一份，互不可见。
- 租户记忆：当前登录账号（一个账号即一个租户）级别的通用记忆，跨员工共享。
  namespace = ("tenant_memories", user_id)。

只依赖 Tortoise（平台/Hermes 路径不 import langchain/langgraph，见 PLATFORM_ROADMAP 4.5）。
法律员工的「我的背景」走 legal 自己的 LangGraph Store，由 employees/legal/api/memory.py 独立维护。
"""
from __future__ import annotations

import uuid
import logging

from shared.config import settings
from shared.models.memory import PlatformMemory

logger = logging.getLogger("shared.memory")

EMPLOYEE_NS = "employee_memories"
TENANT_NS = "tenant_memories"


class MemoryLimitExceeded(Exception):
    """记忆条数达到上限。"""


def employee_ns(user_id: str | int, employee_id: str) -> tuple:
    return (EMPLOYEE_NS, str(user_id), str(employee_id))


def tenant_ns(user_id: str | int) -> tuple:
    return (TENANT_NS, str(user_id))


def _scope(ns: tuple) -> dict:
    """ns 元组 → 表查询条件：("tenant_memories", u) / ("employee_memories", u, e)。"""
    return {
        "namespace": ns[0],
        "user_id": ns[1],
        "employee_id": ns[2] if len(ns) > 2 else None,
    }


def _query(ns: tuple):
    return PlatformMemory.filter(**_scope(ns))


def serialize(item: PlatformMemory) -> dict:
    return {
        "key": item.key,
        "content": item.content,
        "tag": item.tag,
        "created_at": item.created_at.isoformat() if item.created_at else "",
        "updated_at": item.updated_at.isoformat() if item.updated_at else "",
        "created_by": item.created_by,
    }


async def read_items(ns: tuple) -> list[dict]:
    items = await _query(ns).order_by("created_at").limit(settings.USER_MEMORY_MAX_COUNT)
    return [serialize(item) for item in items]


async def add_item(ns: tuple, content: str, tag: str, created_by: str = "") -> str:
    if await _query(ns).count() >= settings.USER_MEMORY_MAX_COUNT:
        raise MemoryLimitExceeded
    key = uuid.uuid4().hex
    await PlatformMemory.create(
        key=key,
        content=content.strip(),
        tag=tag,
        created_by=created_by,
        **_scope(ns),
    )
    return key


async def update_item(
    ns: tuple, key: str, *, content: str | None = None, tag: str | None = None
) -> dict | None:
    """编辑一条记忆（保留原 key / 创建时间 / 创建人）；不存在返回 None。"""
    item = await _query(ns).get_or_none(key=key)
    if item is None:
        return None
    if content is not None:
        item.content = content.strip()
    if tag is not None:
        item.tag = tag.strip() or item.tag
    await item.save()
    return serialize(item)


async def delete_item(ns: tuple, key: str) -> None:
    await _query(ns).filter(key=key).delete()


async def delete_all_items(ns: tuple) -> int:
    """清空某个命名空间下的全部记忆（删除员工时用）。"""
    return await _query(ns).delete()


async def delete_employee_memories(user_id: str | int, employee_id: str) -> int:
    return await delete_all_items(employee_ns(user_id, employee_id))


async def load_injected_memories(user_id: str | None, employee_id: str) -> list[dict]:
    """Hermes 员工对话注入用：员工记忆 + 租户记忆。

    每次请求现查现注入；单层失败仅跳过该层（记忆是增强，不是关键路径）。
    """
    if not user_id:
        return []
    memories: list[dict] = []
    for ns in (employee_ns(user_id, employee_id), tenant_ns(user_id)):
        try:
            items = await _query(ns).order_by("created_at").limit(
                settings.USER_MEMORY_MAX_COUNT
            )
            memories.extend(
                {"content": item.content, "tag": item.tag}
                for item in items if item.content
            )
        except Exception:
            logger.warning("记忆加载失败，跳过该层: %s", ns, exc_info=True)
    return memories


def format_memories_for_prompt(memories: list[dict] | None) -> str:
    """把记忆格式化为 prompt 注入块（与法律 QA 注入口径一致）。"""
    return "\n".join(f"- {m['content']}" for m in (memories or []) if m.get("content"))
