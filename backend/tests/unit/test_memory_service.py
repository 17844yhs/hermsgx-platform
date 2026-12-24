"""平台记忆服务 update_item 单元测试（内存 FakeStore，不依赖 LangGraph / PG）。"""
from types import SimpleNamespace

from shared.memory import service as memory_service


class FakeStore:
    def __init__(self):
        self.items = {}

    async def aget(self, ns, key):
        return self.items.get((ns, key))

    async def aput(self, ns, key, value):
        self.items[(ns, key)] = SimpleNamespace(key=key, value=value)


async def test_update_item_preserves_fields(monkeypatch):
    store = FakeStore()
    ns = ("tenant_memories", "u1")
    store.items[(ns, "k1")] = SimpleNamespace(
        key="k1",
        value={
            "content": "旧内容",
            "tag": "通用",
            "created_at": "t0",
            "created_by": "张三",
        },
    )
    monkeypatch.setattr(memory_service, "get_store", lambda: store)

    updated = await memory_service.update_item(ns, "k1", content=" 新内容 ")
    assert updated["content"] == "新内容"
    assert updated["tag"] == "通用"
    assert updated["created_at"] == "t0"
    assert updated["created_by"] == "张三"
    assert updated["updated_at"]

    # 只改标签时保留原内容
    updated2 = await memory_service.update_item(ns, "k1", tag="身份")
    assert updated2["content"] == "新内容"
    assert updated2["tag"] == "身份"

    # 空白标签回落原标签
    updated3 = await memory_service.update_item(ns, "k1", tag="   ")
    assert updated3["tag"] == "身份"

    # 不存在的 key 返回 None
    assert await memory_service.update_item(ns, "missing", content="x") is None
