from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise.indexes import Index

class Migration(migrations.Migration):
    dependencies = [('models', '0001_initial_baseline')]

    initial = False

    operations = [
        ops.AddIndex(
            model_name='ChatMessageRecord',
            index=Index(fields=['chat_session_id', 'created_at']),
        ),
    ]
