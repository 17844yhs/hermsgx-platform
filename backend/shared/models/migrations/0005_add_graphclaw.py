from tortoise import migrations
from tortoise.migrations import operations as ops
from uuid import uuid4
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0004_add_session_user_index')]

    initial = False

    operations = [
        ops.CreateModel(
            name='GraphClawSkill',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('name', fields.CharField(description='展示名称', max_length=120)),
                ('type', fields.CharField(description='Skill / MCP / Tool / Plugin', max_length=20)),
                ('scope', fields.CharField(null=True, description='local / remote', max_length=20)),
                ('desc', fields.TextField(default='', description='能力描述', unique=False)),
                ('enabled', fields.BooleanField(default=False, description='是否启用')),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'graphclaw_skills', 'app': 'models', 'pk_attr': 'id', 'table_description': '技能连接器（对应 GraphClaw 页面「技能连接器」三 tab）'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='GraphClawTask',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('name', fields.CharField(description='任务名称', max_length=120)),
                ('schedule', fields.CharField(description='展示文案（如：每天 09:00）', max_length=64)),
                ('instruction', fields.TextField(default='', description='到点执行的指令', unique=False)),
                ('enabled', fields.BooleanField(default=True, description='是否启用')),
                ('next_run', fields.CharField(default='—', description='下次执行展示文案', max_length=64)),
                ('last_result', fields.CharField(default='pending', description='success / failed / pending', max_length=16)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
                ('updated_at', fields.DatetimeField(description='更新时间', auto_now=True, auto_now_add=False)),
            ],
            options={'table': 'graphclaw_tasks', 'app': 'models', 'pk_attr': 'id', 'table_description': '定时任务（stage 1 仅持久化展示字段，不真正调度）'},
            bases=['Model'],
        ),
    ]
