"""统一会话管理（阶段 2 最小实现）

平台侧会话索引：员工路由 + thread_id 映射。
各员工的会话状态仍归各自底座——法律助手 checkpoint 在 PG、Nova 在
Hermes SQLite（HERMES_HOME）；本模块只做平台级索引与路由元数据，
阶段 3 由 apps/api 的统一对话路由接入。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Session:
    """一次用户与某员工的对话会话（平台级元数据）。"""

    session_id: str  # 平台唯一会话 ID（与各员工 thread_id 同值透传）
    employee_id: str  # 路由目标员工（registry.get 用）
    user_id: str | None = None  # 归属用户（登录态）
    created_at: datetime = field(default_factory=datetime.now)
    meta: dict = field(default_factory=dict)  # 员工专属路由元数据（预留）


class SessionManager:
    """进程内会话索引（单进程契约下够用；多实例部署时落 PG 再演进）。"""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self, session_id: str, employee_id: str, user_id: str | None = None) -> Session:
        if session_id in self._sessions:
            raise ValueError(f"会话已存在: {session_id}")
        session = Session(session_id=session_id, employee_id=employee_id, user_id=user_id)
        self._sessions[session_id] = session
        return session

    def get(self, session_id: str) -> Session:
        try:
            return self._sessions[session_id]
        except KeyError:
            raise KeyError(f"会话不存在: {session_id!r}") from None

    def list_by_user(self, user_id: str) -> list[Session]:
        return [s for s in self._sessions.values() if s.user_id == user_id]
