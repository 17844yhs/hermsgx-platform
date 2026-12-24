"""平台记忆服务测试（Tortoise PG 表 platform_memories，不再依赖 LangGraph Store）。"""
import uuid

import pytest

from shared.memory import service as memory_service
from shared.models.user import User


async def _create_user() -> User:
    return await User.create(
        username=f"u{uuid.uuid4().hex[:8]}",
        email=f"{uuid.uuid4().hex[:8]}@test.com",
        hashed_password="x",
    )


async def test_update_item_preserves_fields(client):
    user = await _create_user()
    ns = memory_service.tenant_ns(user.id)
    key = await memory_service.add_item(ns, "旧内容", "通用", "张三")

    updated = await memory_service.update_item(ns, key, content=" 新内容 ")
    assert updated["content"] == "新内容"
    assert updated["tag"] == "通用"
    assert updated["created_at"]
    assert updated["updated_at"]
    assert updated["created_by"] == "张三"

    # 只改标签时保留原内容
    updated2 = await memory_service.update_item(ns, key, tag="身份")
    assert updated2["content"] == "新内容"
    assert updated2["tag"] == "身份"

    # 空白标签回落原标签
    updated3 = await memory_service.update_item(ns, key, tag="   ")
    assert updated3["tag"] == "身份"

    # 不存在的 key 返回 None
    assert await memory_service.update_item(ns, "missing", content="x") is None


async def test_employee_and_tenant_scopes_isolated(client):
    user = await _create_user()
    emp_ns = memory_service.employee_ns(user.id, "emp-1")
    tenant_ns = memory_service.tenant_ns(user.id)
    await memory_service.add_item(emp_ns, "员工记忆", "背景")
    await memory_service.add_item(tenant_ns, "租户记忆", "背景")

    assert [x["content"] for x in await memory_service.read_items(emp_ns)] == ["员工记忆"]
    assert [x["content"] for x in await memory_service.read_items(tenant_ns)] == ["租户记忆"]

    # 删除员工记忆不影响租户记忆
    assert await memory_service.delete_employee_memories(user.id, "emp-1") == 1
    assert await memory_service.read_items(emp_ns) == []
    assert len(await memory_service.read_items(tenant_ns)) == 1


async def test_add_item_limit(client, monkeypatch):
    from shared.config import settings

    monkeypatch.setattr(settings, "USER_MEMORY_MAX_COUNT", 2)
    user = await _create_user()
    ns = memory_service.tenant_ns(user.id)
    await memory_service.add_item(ns, "a", "背景")
    await memory_service.add_item(ns, "b", "背景")
    with pytest.raises(memory_service.MemoryLimitExceeded):
        await memory_service.add_item(ns, "c", "背景")


async def test_delete_item_only_removes_target(client):
    user = await _create_user()
    ns = memory_service.tenant_ns(user.id)
    key = await memory_service.add_item(ns, "待删", "背景")
    await memory_service.add_item(ns, "保留", "背景")

    await memory_service.delete_item(ns, key)
    assert [x["content"] for x in await memory_service.read_items(ns)] == ["保留"]


async def test_load_injected_memories_combines_layers(client):
    user = await _create_user()
    await memory_service.add_item(
        memory_service.employee_ns(user.id, "emp-1"), "员工记忆", "背景"
    )
    await memory_service.add_item(memory_service.tenant_ns(user.id), "租户记忆", "背景")

    memories = await memory_service.load_injected_memories(str(user.id), "emp-1")
    assert {m["content"] for m in memories} == {"员工记忆", "租户记忆"}
    block = memory_service.format_memories_for_prompt(memories)
    assert block.count("- ") == 2
