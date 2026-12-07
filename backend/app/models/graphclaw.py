"""GraphClaw 能力目录数据模型（阶段 1：把前端 mock 接成真库）。

- GraphClawSkill：技能连接器（Skill / MCP / Tool / Plugin）
- GraphClawTask：定时任务（stage 1 只存展示字段，真 cron 执行留到阶段 3）
"""
from tortoise import fields
from tortoise.models import Model


class GraphClawSkill(Model):
    """技能连接器（对应 GraphClaw 页面「技能连接器」三 tab）"""

    id = fields.UUIDField(pk=True)
    name = fields.CharField(max_length=120, description="展示名称")
    type = fields.CharField(max_length=20, description="Skill / MCP / Tool / Plugin")
    # 仅 MCP / Tool 有本地/远程之分，Skill / Plugin 为 NULL
    scope = fields.CharField(max_length=20, null=True, description="local / remote")
    desc = fields.TextField(default="", description="能力描述")
    enabled = fields.BooleanField(default=False, description="是否启用")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "graphclaw_skills"
        ordering = ["created_at"]

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "type": self.type,
            "scope": self.scope,
            "desc": self.desc,
            "enabled": self.enabled,
        }


class GraphClawTask(Model):
    """定时任务（stage 1 仅持久化展示字段，不真正调度）"""

    id = fields.UUIDField(pk=True)
    name = fields.CharField(max_length=120, description="任务名称")
    schedule = fields.CharField(max_length=64, description="展示文案（如：每天 09:00）")
    instruction = fields.TextField(default="", description="到点执行的指令")
    enabled = fields.BooleanField(default=True, description="是否启用")
    next_run = fields.CharField(max_length=64, default="—", description="下次执行展示文案")
    last_result = fields.CharField(
        max_length=16, default="pending", description="success / failed / pending"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "graphclaw_tasks"
        ordering = ["created_at"]

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "schedule": self.schedule,
            "instruction": self.instruction,
            "enabled": self.enabled,
            "next_run": self.next_run,
            "last_result": self.last_result,
        }
