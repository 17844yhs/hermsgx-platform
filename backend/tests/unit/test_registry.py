"""core/ 单测：EmployeeRegistry 注册/查询/去重 + SessionManager 会话索引

阶段 2 新增的调度层最小实现（registry/session/adapter）在此验证；
员工对话本身（Nova/LegalMindWorkflow）由各自的 API/集成测试覆盖。
"""
import inspect

import pytest

from core.registry import Employee, EmployeeRegistry, default_registry
from core.session import SessionManager


# ── registry ──


def test_default_registry_has_two_employees():
    r = default_registry()
    assert {e.id for e in r.list()} == {"nova", "legal"}
    # 两个员工都有 handler（nova 一次性返回 str；legal 流式返回 AsyncIterator）
    assert r.get("nova").handler is not None
    assert r.get("legal").handler is not None


def test_register_duplicate_id_rejected():
    r = EmployeeRegistry()
    r.register(Employee(id="a", name="A"))
    with pytest.raises(ValueError, match="员工 id 重复"):
        r.register(Employee(id="a", name="A2"))


def test_get_unknown_employee_raises():
    with pytest.raises(KeyError, match="未注册的员工"):
        EmployeeRegistry().get("ghost")


def test_contains_and_len():
    r = default_registry()
    assert "nova" in r and "ghost" not in r
    assert len(r) == 2


# ── adapter（员工层统一入口签名约定）──


def test_legal_stream_signature_matches_handler_contract():
    from employees.legal.adapter import legal_stream

    params = list(inspect.signature(legal_stream).parameters)
    assert params == ["message", "thread_id", "user_id"]


# ── session ──


def test_session_create_get_and_user_index():
    sm = SessionManager()
    sm.create("s1", "legal", "u1")
    sm.create("s2", "nova", "u1")
    sm.create("s3", "legal", "u2")
    assert sm.get("s1").employee_id == "legal"
    assert sm.get("s1").user_id == "u1"
    assert {s.session_id for s in sm.list_by_user("u1")} == {"s1", "s2"}


def test_session_duplicate_and_missing_rejected():
    sm = SessionManager()
    sm.create("s1", "legal")
    with pytest.raises(ValueError, match="会话已存在"):
        sm.create("s1", "nova")
    with pytest.raises(KeyError, match="会话不存在"):
        sm.get("ghost")
