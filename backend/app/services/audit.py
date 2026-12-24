"""审计日志写入：删除等不可逆操作统一走这里，记录操作人/对象/时间/详情。"""
from typing import Any

from shared.models.audit import AuditLog
from shared.models.user import User


async def record_audit(
    user: User,
    *,
    action: str,
    target_type: str,
    target_id: str,
    target_name: str = "",
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    return await AuditLog.create(
        user=user,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        target_name=(target_name or "")[:200],
        detail=detail or {},
    )
