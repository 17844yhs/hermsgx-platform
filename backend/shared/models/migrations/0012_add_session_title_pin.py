from tortoise import fields, migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """会话支持用户重命名（title）与置顶（pinned）。

    Tortoise 的 AddField 不会给存量行回填默认值，所以两步走：
    先加可空列 → 回填默认值 → 收紧为 NOT NULL。
    """

    dependencies = [('models', '0011_add_graphclaw_task_runs')]

    initial = False

    operations = [
        ops.AddField(
            model_name='ChatSession',
            name='title',
            field=fields.CharField(
                null=True,
                default='',
                description='会话标题（空则取首条用户提问）',
                max_length=100,
            ),
        ),
        ops.RunSQL(
            sql="UPDATE chat_sessions SET title = '' WHERE title IS NULL"
        ),
        ops.AlterField(
            model_name='ChatSession',
            name='title',
            field=fields.CharField(
                default='',
                description='会话标题（空则取首条用户提问）',
                max_length=100,
            ),
        ),
        ops.AddField(
            model_name='ChatSession',
            name='pinned',
            field=fields.BooleanField(
                null=True, default=False, description='是否置顶'
            ),
        ),
        ops.RunSQL(
            sql="UPDATE chat_sessions SET pinned = FALSE WHERE pinned IS NULL"
        ),
        ops.AlterField(
            model_name='ChatSession',
            name='pinned',
            field=fields.BooleanField(default=False, description='是否置顶'),
        ),
    ]
