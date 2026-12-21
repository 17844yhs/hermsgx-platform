from uuid import uuid4

from tortoise import fields, migrations
from tortoise.indexes import Index
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    dependencies = [('models', '0005_add_graphclaw')]

    initial = False

    operations = [
        # 会话归属员工：存量会话全部归到法律助手（与旧行为一致）。
        # 三步走：先加可空列（存量行不会因 NOT NULL 失败）→ 回填 → 收紧为 NOT NULL+DEFAULT
        ops.AddField(
            model_name='ChatSession',
            name='employee_id',
            field=fields.CharField(
                null=True,
                default='legal',
                description='归属员工（registry id 或自建员工 UUID）',
                max_length=40,
            ),
        ),
        ops.RunSQL(sql="UPDATE chat_sessions SET employee_id = 'legal' WHERE employee_id IS NULL"),
        ops.AlterField(
            model_name='ChatSession',
            name='employee_id',
            field=fields.CharField(
                default='legal',
                description='归属员工（registry id 或自建员工 UUID）',
                max_length=40,
            ),
        ),
        # 库层面也留默认值：非 ORM 写入路径（脚本/手工 SQL）不会漏字段
        ops.RunSQL(
            sql="ALTER TABLE chat_sessions ALTER COLUMN employee_id SET DEFAULT 'legal'"
        ),
        ops.AddIndex(
            model_name='ChatSession',
            index=Index(fields=['user_id', 'employee_id', 'created_at']),
        ),
        ops.CreateModel(
            name='PlatformEmployee',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('name', fields.CharField(description='员工名（展示）', max_length=60)),
                ('desc', fields.TextField(default='', description='一句话职责', unique=False)),
                ('emoji', fields.CharField(default='🤖', description='头像字符', max_length=8)),
                ('skills', fields.JSONField(default=list, description='装配的技能名列表')),
                ('system_prompt', fields.TextField(default='', description='由名称+职责+技能生成的人设', unique=False)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
                ('user', fields.ForeignKeyField(
                    'models.User',
                    related_name='employees',
                    description='归属用户',
                    on_delete=fields.CASCADE,
                )),
            ],
            options={
                'table': 'platform_employees',
                'app': 'models',
                'pk_attr': 'id',
                'table_description': '平台自建员工（技能装配产物）',
            },
            bases=['Model'],
        ),
        ops.AddIndex(
            model_name='PlatformEmployee',
            index=Index(fields=['user_id']),
        ),
    ]
