"""平台记忆服务（工作台员工记忆 / 租户记忆）。

分层口径（以「当前登录账号」为主体）：
- 员工记忆：某个数字员工记住了关于「我」的什么。
  namespace = ("employee_memories", user_id, employee_id)，同一用户在不同员工下各有一份，互不可见。
- 租户记忆：当前登录账号（一个账号即一个租户）级别的通用记忆，跨员工共享。
  namespace = ("tenant_memories", user_id)。

法律员工的「我的背景」走旧单层 ("memories", user_id)，由 employees/legal/api/memory.py 独立维护。
注意前缀必须互不重叠：LangGraph Store 的 asearch 是前缀匹配，若工作台员工记忆也以
"memories" 开头，法律按 ("memories", user_id) 搜索时会把员工记忆一并搜出来。
"""
from __future__ import annotations

import uuid
import logging
from datetime import datetime, timezone

from shared.config import settings
from shared.llm.checkpoint import get_store

logger = logging.getLogger("shared.memory")

EMPLOYEE_NS = "employee_memories"
TENANT_NS = "tenant_memories"


class MemoryLimitExceeded(Exception):
    """记忆条数达到上限。"""


def employee_ns(user_id: str | int, employee_id: str) -> tuple:
    return (EMPLOYEE_NS, str(user_id), str(employee_id))


def tenant_ns(user_id: str | int) -> tuple:
    return (TENANT_NS, str(user_id))


def serialize(item) -> dict:
    return {
        "key": item.key,
        "content": item.value.get("content", ""),
        "tag": item.value.get("tag", "背景"),
        "created_at": item.value.get("created_at", ""),
        "updated_at": item.value.get("updated_at", ""),
        "created_by": item.value.get("created_by", ""),
    }


async def read_items(ns: tuple) -> list[dict]:
    items = await get_store().asearch(ns, limit=settings.USER_MEMORY_MAX_COUNT)
    return [serialize(item) for item in items]


async def add_item(ns: tuple, content: str, tag: str, created_by: str = "") -> str:
    store = get_store()
    existing = await store.asearch(ns, limit=settings.USER_MEMORY_MAX_COUNT)
    if len(existing) >= settings.USER_MEMORY_MAX_COUNT:
        raise MemoryLimitExceeded
    key = uuid.uuid4().hex
    await store.aput(ns, key, {
        "content": content.strip(),
        "tag": tag,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": created_by,
    })
    return key


async def update_item(
    ns: tuple, key: str, *, content: str | None = None, tag: str | None = None
) -> dict | None:
    """编辑一条记忆（保留原 key / 创建时间 / 创建人）；不存在返回 None。"""
    store = get_store()
    item = await store.aget(ns, key)
    if item is None:
        return None
    value = dict(item.value)
    if content is not None:
        value["content"] = content.strip()
    if tag is not None:
        value["tag"] = tag.strip() or value.get("tag", "背景")
    value["updated_at"] = datetime.now(timezone.utc).isoformat()
    await store.aput(ns, key, value)
    return {
        "key": key,
        "content": value.get("content", ""),
        "tag": value.get("tag", "背景"),
        "created_at": value.get("created_at", ""),
        "updated_at": value.get("updated_at", ""),
        "created_by": value.get("created_by", ""),
    }


async def delete_item(ns: tuple, key: str) -> None:
    await get_store().adelete(ns, key)


async def delete_all_items(ns: tuple) -> int:
    """清空某个命名空间下的全部记忆（删除员工时用）。"""
    store = get_store()
    items = await store.asearch(ns, limit=settings.USER_MEMORY_MAX_COUNT)
    for item in items:
        await store.adelete(ns, item.key)
    return len(items)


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
            items = await get_store().asearch(ns, limit=settings.USER_MEMORY_MAX_COUNT)
            memories.extend(item.value for item in items if item.value.get("content"))
        except Exception:
            logger.warning("记忆加载失败，跳过该层: %s", ns, exc_info=True)
    return memories


def format_memories_for_prompt(memories: list[dict] | None) -> str:
    """把记忆格式化为 prompt 注入块（与法律 QA 注入口径一致）。"""
    return "\n".join(f"- {m['content']}" for m in (memories or []) if m.get("content"))
