from tortoise import migrations
from tortoise.migrations import operations as ops
from orjson import loads
from tortoise.fields.data import JSON_DUMPS
from tortoise import fields

class Migration(migrations.Migration):
    dependencies = [('models', '0002_add_message_list_index')]

    initial = False

    operations = [
        ops.AddField(
            model_name='ChatMessageRecord',
            name='usage',
            field=fields.JSONField(null=True, description='LLM token 消耗（input/output/total_tokens + calls，仅 assistant 消息）', encoder=JSON_DUMPS, decoder=loads),
        ),
    ]
