from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise.indexes import Index

class Migration(migrations.Migration):
    dependencies = [('models', '0003_add_message_usage')]

    initial = False

    operations = [
        ops.AddIndex(
            model_name='ChatSession',
            index=Index(fields=['user_id', 'created_at']),
        ),
    ]
