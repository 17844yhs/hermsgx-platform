"""操作审计日志模型：删除等不可逆操作统一落库留痕。"""
from uuid import uuid4

from tortoise import fields
from tortoise.models import Model


class AuditLog(Model):
    id = fields.UUIDField(pk=True, default=uuid4, description="审计记录ID")
    user = fields.ForeignKeyField(
        "models.User",
        related_name="audit_logs",
        on_delete=fields.CASCADE,
        description="操作人",
    )
    action = fields.CharField(
        max_length=64, description="动作标识（如 employee.delete / session.delete）"
    )
    target_type = fields.CharField(
        max_length=32, description="操作对象类型（employee / session）"
    )
    target_id = fields.CharField(max_length=100, description="操作对象 ID")
    target_name = fields.CharField(
        max_length=200, default="", description="操作对象名称快照"
    )
    detail = fields.JSONField(
        default=dict, description="操作详情（删除的会话数/消息数等）"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="操作时间")

    class Meta:
        table = "audit_logs"
        indexes = [
            ("user_id", "created_at"),
            ("action", "created_at"),
        ]
