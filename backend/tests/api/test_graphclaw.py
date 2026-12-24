"""GraphClaw API 集成测试（黑盒）：认证闸门 + skills/tasks/自动化历史 CRUD + 非法 UUID。

每个测试由 client 夹具重建 legal_db_test，lifespan 里的 seed 会写入
8 条技能连接器 + 3 条自动化任务 + 示例执行历史，因此可以直接断言默认数据。
"""
import uuid


async def test_requires_auth(client):
    resp = await client.get("/api/v1/graphclaw/skills")
    assert resp.status_code == 401
    assert resp.json()["code"] == "AUTH_001"


async def test_skills_seeded(client, auth_headers):
    resp = await client.get("/api/v1/graphclaw/skills", headers=auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 8
    assert len(body["skills"]) == 8
    assert {s["type"] for s in body["skills"]} == {"Skill", "MCP", "Tool", "Plugin"}
    assert any(s["scope"] == "local" for s in body["skills"])


async def test_skill_crud(client, auth_headers):
    created = await client.post(
        "/api/v1/graphclaw/skills",
        headers=auth_headers,
        json={
            "name": "测试技能",
            "type": "Skill",
            "desc": "集成测试创建",
            "enabled": False,
        },
    )
    assert created.status_code == 200
    skill = created.json()
    assert skill["name"] == "测试技能"
    assert skill["scope"] is None
    assert skill["enabled"] is False

    # 列表里能看到（seed 8 + 新增 1）
    listed = await client.get("/api/v1/graphclaw/skills", headers=auth_headers)
    assert listed.json()["total"] == 9

    # 部分更新：只改 enabled
    updated = await client.patch(
        f"/api/v1/graphclaw/skills/{skill['id']}",
        headers=auth_headers,
        json={"enabled": True},
    )
    assert updated.status_code == 200
    assert updated.json()["enabled"] is True
    assert updated.json()["name"] == "测试技能"

    deleted = await client.delete(
        f"/api/v1/graphclaw/skills/{skill['id']}", headers=auth_headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    listed = await client.get("/api/v1/graphclaw/skills", headers=auth_headers)
    assert listed.json()["total"] == 8


async def test_tasks_seeded_and_crud(client, auth_headers):
    resp = await client.get("/api/v1/graphclaw/tasks", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 3

    created = await client.post(
        "/api/v1/graphclaw/tasks",
        headers=auth_headers,
        json={"name": "测试任务", "instruction": "输出 hello", "schedule": "每小时"},
    )
    assert created.status_code == 200
    task = created.json()
    assert task["enabled"] is True
    assert task["next_run"] == "已排期"
    assert task["last_result"] == "pending"

    # 暂停后 next_run 归零，恢复后重新排期
    paused = await client.patch(
        f"/api/v1/graphclaw/tasks/{task['id']}",
        headers=auth_headers,
        json={"enabled": False},
    )
    assert paused.json()["next_run"] == "—"

    resumed = await client.patch(
        f"/api/v1/graphclaw/tasks/{task['id']}",
        headers=auth_headers,
        json={"enabled": True},
    )
    assert resumed.json()["next_run"] == "已排期"

    deleted = await client.delete(
        f"/api/v1/graphclaw/tasks/{task['id']}", headers=auth_headers
    )
    assert deleted.status_code == 200
    listed = await client.get("/api/v1/graphclaw/tasks", headers=auth_headers)
    assert listed.json()["total"] == 3


async def test_task_history(client, auth_headers):
    tasks = (await client.get("/api/v1/graphclaw/tasks", headers=auth_headers)).json()["tasks"]
    daily = next(t for t in tasks if t["name"] == "每日法规快报")

    resp = await client.get(
        f"/api/v1/graphclaw/tasks/{daily['id']}/history", headers=auth_headers
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 1
    first = body["history"][0]
    assert first["task_id"] == daily["id"]
    assert first["status"] in {"success", "failed"}
    assert first["summary"]
    assert first["executed_at"]
    # 按执行时间倒序（最新在前）
    times = [r["executed_at"] for r in body["history"]]
    assert times == sorted(times, reverse=True)

    # 新建自动化默认没有历史记录
    created = await client.post(
        "/api/v1/graphclaw/tasks",
        headers=auth_headers,
        json={"name": "无历史任务", "instruction": "输出 hello", "schedule": "每小时"},
    )
    new_task = created.json()
    empty = await client.get(
        f"/api/v1/graphclaw/tasks/{new_task['id']}/history", headers=auth_headers
    )
    assert empty.status_code == 200
    assert empty.json() == {"history": [], "total": 0}

    # 删除自动化后历史入口不可访问（任务不存在 404）
    await client.delete(f"/api/v1/graphclaw/tasks/{new_task['id']}", headers=auth_headers)
    gone = await client.get(
        f"/api/v1/graphclaw/tasks/{new_task['id']}/history", headers=auth_headers
    )
    assert gone.status_code == 404

    bad = uuid.uuid4().hex + "-not-a-uuid"
    bad_resp = await client.get(
        f"/api/v1/graphclaw/tasks/{bad}/history", headers=auth_headers
    )
    assert bad_resp.status_code == 404
    assert bad_resp.json()["code"] == "GRAPHCLAW_001"


async def test_invalid_uuid_returns_404(client, auth_headers):
    bad = uuid.uuid4().hex + "-not-a-uuid"
    # PATCH 带空对象（所有字段可选，先过 body 校验再进 path 解析）
    patch_resp = await client.patch(
        f"/api/v1/graphclaw/skills/{bad}", headers=auth_headers, json={}
    )
    delete_resp = await client.delete(
        f"/api/v1/graphclaw/tasks/{bad}", headers=auth_headers
    )
    for resp in (patch_resp, delete_resp):
        assert resp.status_code == 404
        assert resp.json()["code"] == "GRAPHCLAW_001"
