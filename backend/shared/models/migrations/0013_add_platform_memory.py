from tortoise import fields, migrations
from tortoise.indexes import Index
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """平台记忆改自建 PG 表（Hermes 员工记忆/租户记忆，不再走 LangGraph Store）。"""

    dependencies = [('models', '0012_add_session_title_pin')]

    initial = False

    operations = [
        ops.CreateModel(
            name='PlatformMemory',
            fields=[
                ('id', fields.IntField(
                    generated=True,
                    primary_key=True,
                    unique=True,
                    db_index=True,
                    description='主键ID',
                )),
                ('namespace', fields.CharField(
                    description='记忆域：employee_memories / tenant_memories',
                    max_length=40,
                )),
                ('user_id', fields.CharField(
                    description='用户 id（str(user.id)）',
                    max_length=64,
                )),
                ('employee_id', fields.CharField(
                    null=True,
                    description='员工 id；租户层为空',
                    max_length=64,
                )),
                ('key', fields.CharField(
                    unique=True,
                    description='记忆条目 key（uuid4 hex）',
                    max_length=32,
                )),
                ('content', fields.TextField(description='记忆正文')),
                ('tag', fields.CharField(
                    default='背景',
                    description='分类标签',
                    max_length=20,
                )),
                ('created_by', fields.CharField(
                    default='',
                    description='创建人展示名',
                    max_length=60,
                )),
                ('created_at', fields.DatetimeField(
                    description='创建时间',
                    auto_now=False,
                    auto_now_add=True,
                )),
                ('updated_at', fields.DatetimeField(
                    description='更新时间',
                    auto_now=True,
                    auto_now_add=False,
                )),
            ],
            options={
                'table': 'platform_memories',
                'app': 'models',
                'pk_attr': 'id',
                'table_description': '平台记忆（员工记忆/租户记忆）',
            },
            bases=['Model'],
        ),
        ops.AddIndex(
            model_name='PlatformMemory',
            index=Index(fields=['namespace', 'user_id', 'employee_id']),
        ),
        ops.AddIndex(
            model_name='PlatformMemory',
            index=Index(fields=['namespace', 'user_id', 'employee_id', 'created_at']),
        ),
    ]
