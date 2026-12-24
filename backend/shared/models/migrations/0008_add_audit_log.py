from uuid import uuid4

from tortoise import fields, migrations
from tortoise.indexes import Index
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    dependencies = [('models', '0007_nova_sessions_to_legal')]

    initial = False

    operations = [
        ops.CreateModel(
            name='AuditLog',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True, description='审计记录ID')),
                ('action', fields.CharField(description='动作标识（如 employee.delete / session.delete）', max_length=64)),
                ('target_type', fields.CharField(description='操作对象类型（employee / session）', max_length=32)),
                ('target_id', fields.CharField(description='操作对象 ID', max_length=100)),
                ('target_name', fields.CharField(default='', description='操作对象名称快照', max_length=200)),
                ('detail', fields.JSONField(default=dict, description='操作详情（删除的会话数/消息数等）')),
                ('created_at', fields.DatetimeField(auto_now_add=True, description='操作时间')),
                ('user', fields.ForeignKeyField(
                    'models.User',
                    related_name='audit_logs',
                    description='操作人',
                    on_delete=fields.CASCADE,
                )),
            ],
            options={
                'table': 'audit_logs',
                'app': 'models',
                'pk_attr': 'id',
                'table_description': '操作审计日志',
            },
            bases=['Model'],
        ),
        ops.AddIndex(
            model_name='AuditLog',
            index=Index(fields=['user_id', 'created_at']),
        ),
        ops.AddIndex(
            model_name='AuditLog',
            index=Index(fields=['action', 'created_at']),
        ),
    ]
