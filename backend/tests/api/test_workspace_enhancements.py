"""工作台体验增强 API 测试：会话重命名/置顶、复制员工、记忆编辑接口。"""
import uuid

from shared.memory import service as memory_service
from shared.models.chat import ChatMessageRecord, ChatSession
from shared.models.user import User


async def test_session_rename_and_pin(client, auth_headers):
    user = await User.all().first()
    s1 = await ChatSession.create(
        user=user, session_id=f"s1-{uuid.uuid4().hex[:8]}", employee_id="legal"
    )
    await ChatMessageRecord.create(
        chat_session=s1, role="user", content="第一次提问的内容"
    )
    s2 = await ChatSession.create(
        user=user, session_id=f"s2-{uuid.uuid4().hex[:8]}", employee_id="legal"
    )

    listed = await client.get("/api/v1/chat/sessions", headers=auth_headers)
    assert listed.status_code == 200
    items = listed.json()["sessions"]
    assert len(items) == 2
    one = next(x for x in items if x["session_id"] == s1.session_id)
    assert one["title"] == "第一次提问的内容"
    assert one["custom_title"] == ""
    assert one["pinned"] is False

    # 重命名（首尾空白裁剪）
    renamed = await client.patch(
        f"/api/v1/chat/sessions/{s1.session_id}",
        headers=auth_headers,
        json={"title": "  合同审查  "},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "合同审查"
    assert renamed.json()["custom_title"] == "合同审查"

    # 置顶后排在最前
    ok = await client.patch(
        f"/api/v1/chat/sessions/{s2.session_id}",
        headers=auth_headers,
        json={"pinned": True},
    )
    assert ok.status_code == 200
    listed = await client.get("/api/v1/chat/sessions", headers=auth_headers)
    assert listed.json()["sessions"][0]["session_id"] == s2.session_id
    assert listed.json()["sessions"][0]["pinned"] is True

    # 清空标题 → 回落首条提问
    cleared = await client.patch(
        f"/api/v1/chat/sessions/{s1.session_id}",
        headers=auth_headers,
        json={"title": "   "},
    )
    assert cleared.json()["title"] == "第一次提问的内容"
    assert cleared.json()["custom_title"] == ""

    # 不存在的会话 → 404
    missing = await client.patch(
        "/api/v1/chat/sessions/not-exist",
        headers=auth_headers,
        json={"pinned": True},
    )
    assert missing.status_code == 404


async def test_create_employee_with_quick_prompts(client, auth_headers):
    resp = await client.post(
        "/api/v1/employees",
        headers=auth_headers,
        json={
            "name": "合同审查助手",
            "desc": "审查合同",
            "skills": [],
            "quick_prompts": ["帮我审查一份合同", "帮我审查一份合同", "  "],
        },
    )
    assert resp.status_code == 200
    emp = resp.json()
    assert emp["quick_prompts"] == ["帮我审查一份合同"]

    detail = await client.get(f"/api/v1/employees/{emp['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["quick_prompts"] == ["帮我审查一份合同"]


async def test_memory_patch_validation_and_update(client, auth_headers, monkeypatch):
    captured = {}

    async def fake_update(ns, key, *, content=None, tag=None):
        captured.update(ns=ns, key=key, content=content, tag=tag)
        return {"key": key, "content": content or "旧内容", "tag": tag or "背景"}

    monkeypatch.setattr(memory_service, "update_item", fake_update)

    resp = await client.patch(
        "/api/v1/memory/tenant/k1",
        headers=auth_headers,
        json={"content": "新内容", "tag": "偏好"},
    )
    assert resp.status_code == 200
    assert resp.json()["content"] == "新内容"
    assert captured["content"] == "新内容"
    assert captured["tag"] == "偏好"

    # 空白内容 / 什么都没传 → 400
    bad = await client.patch(
        "/api/v1/memory/tenant/k1", headers=auth_headers, json={"content": "   "}
    )
    assert bad.status_code == 400
    empty = await client.patch(
        "/api/v1/memory/tenant/k1", headers=auth_headers, json={}
    )
    assert empty.status_code == 400

    async def fake_none(ns, key, *, content=None, tag=None):
        return None

    monkeypatch.setattr(memory_service, "update_item", fake_none)
    missing = await client.patch(
        "/api/v1/memory/employee/emp-1/k1",
        headers=auth_headers,
        json={"tag": "背景"},
    )
    assert missing.status_code == 404
