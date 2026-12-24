"""平台记忆模型（工作台员工记忆 / 租户记忆，自建 PG 表，不依赖 LangGraph Store）。"""
from tortoise import fields
from tortoise.models import Model


class PlatformMemory(Model):
    id = fields.IntField(pk=True, description="主键ID")
    namespace = fields.CharField(
        max_length=40,
        description="记忆域：employee_memories / tenant_memories",
    )
    user_id = fields.CharField(max_length=64, description="用户 id（str(user.id)）")
    employee_id = fields.CharField(
        max_length=64, null=True, description="员工 id；租户层为空"
    )
    key = fields.CharField(max_length=32, unique=True, description="记忆条目 key（uuid4 hex）")
    content = fields.TextField(description="记忆正文")
    tag = fields.CharField(max_length=20, default="背景", description="分类标签")
    created_by = fields.CharField(max_length=60, default="", description="创建人展示名")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "platform_memories"
        indexes = [
            ("namespace", "user_id", "employee_id"),
            ("namespace", "user_id", "employee_id", "created_at"),
        ]
