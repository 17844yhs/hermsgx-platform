from uuid import uuid4

from tortoise import fields, migrations
from tortoise.indexes import Index
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """自动化任务执行历史表：每个任务多条运行记录（状态/摘要/耗时/执行时间）。"""

    dependencies = [('models', '0010_add_quick_prompts')]

    initial = False

    operations = [
        ops.CreateModel(
            name='GraphClawTaskRun',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('status', fields.CharField(default='success', description='success / failed', max_length=16)),
                ('source', fields.CharField(default='schedule', description='schedule / manual', max_length=16)),
                ('summary', fields.TextField(default='', description='执行结果摘要', unique=False)),
                ('duration_ms', fields.IntField(default=0, description='执行耗时（毫秒）')),
                ('executed_at', fields.DatetimeField(description='执行时间')),
                ('task', fields.ForeignKeyField(
                    'models.GraphClawTask',
                    related_name='runs',
                    description='所属自动化任务',
                    on_delete=fields.CASCADE,
                )),
            ],
            options={
                'table': 'graphclaw_task_runs',
                'app': 'models',
                'pk_attr': 'id',
                'table_description': '自动化执行历史：每次运行一条记录，按执行时间倒序展示。',
            },
            bases=['Model'],
        ),
        ops.AddIndex(
            model_name='GraphClawTaskRun',
            index=Index(fields=['task_id', 'executed_at']),
        ),
    ]
