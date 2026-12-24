"""GraphClaw 能力目录数据模型（阶段 1：把前端 mock 接成真库）。

- GraphClawSkill：技能连接器（Skill / MCP / Tool / Plugin）
- GraphClawTask：自动化任务（stage 1 只存展示字段，真调度执行留到阶段 3）
- GraphClawTaskRun：自动化的执行历史（每次运行的状态 / 摘要 / 耗时）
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
    """自动化任务（stage 1 仅持久化展示字段，不真正调度）"""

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


class GraphClawTaskRun(Model):
    """自动化执行历史：每次运行一条记录，按执行时间倒序展示。"""

    id = fields.UUIDField(pk=True)
    task = fields.ForeignKeyField(
        "models.GraphClawTask",
        related_name="runs",
        on_delete=fields.CASCADE,
        description="所属自动化任务",
    )
    status = fields.CharField(
        max_length=16, default="success", description="success / failed"
    )
    source = fields.CharField(
        max_length=16, default="schedule", description="schedule / manual"
    )
    summary = fields.TextField(default="", description="执行结果摘要")
    duration_ms = fields.IntField(default=0, description="执行耗时（毫秒）")
    executed_at = fields.DatetimeField(description="执行时间")

    class Meta:
        table = "graphclaw_task_runs"
        ordering = ["-executed_at"]
        indexes = [("task_id", "executed_at")]

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "task_id": str(self.task_id),
            "status": self.status,
            "source": self.source,
            "summary": self.summary,
            "duration_ms": self.duration_ms,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
        }
