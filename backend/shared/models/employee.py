"""平台自建员工（技能装配产物）。

内置员工（Hermes / 法律助手）由 `core.registry` 在装配期用代码注册，不入库——
它们是随代码发布的固定能力。本表只存用户在「新建员工」里自己装配出来的员工：
名称 + 一句话职责 + 技能组合 + 由技能推导出的人设 prompt。

阶段定位：员工 = 技能组合的具象化。同一套 Hermes 底座，装配不同技能就是不同员工。
"""
from tortoise import fields
from tortoise.models import Model


class PlatformEmployee(Model):
    id = fields.UUIDField(pk=True)
    user = fields.ForeignKeyField(
        "models.User", related_name="employees", on_delete=fields.CASCADE
    )
    name = fields.CharField(max_length=60, description="员工名（展示）")
    desc = fields.TextField(default="", description="一句话职责")
    emoji = fields.CharField(max_length=8, default="🤖", description="头像字符")
    # 技能名列表（来自 graphclaw_skills 的名称），装配进 system_prompt 与对话上下文
    skills = fields.JSONField(default=list, description="装配的技能名列表")
    system_prompt = fields.TextField(default="", description="系统提示词（员工详情里手动维护）")
    # 对话空态的快捷问题（员工详情里自行配置；留空则空态不展示）
    quick_prompts = fields.JSONField(default=list, description="空态快捷问题列表")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "platform_employees"
        ordering = ["created_at"]
        indexes = [("user_id",)]

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "name": self.name,
            "desc": self.desc,
            "emoji": self.emoji,
            "skills": self.skills or [],
            "system_prompt": self.system_prompt or "",
            "quick_prompts": self.quick_prompts or [],
            "builtin": False,
            # 数字员工不是定制化：前端的「数字员工 vs 定制化员工」分流靠这个字段
            "custom": False,
            # 自建员工一律跑在 Hermes 底座上（前端据此显示「Hermes 底座」徽标）
            "engine": "hermes",
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
