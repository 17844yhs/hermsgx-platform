from tortoise import migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """Hermes 从「内置员工」改为「所有新建员工的底座」后，旧数据收敛。

    上一版把 Hermes 作为员工（employee_id='nova'）暴露过，存量会话在员工列表里
    已经没有归属，统一归到法律员工，保证左栏不出现"孤儿会话"。
    """

    dependencies = [('models', '0006_add_employee')]

    initial = False

    operations = [
        ops.RunSQL(
            sql="UPDATE chat_sessions SET employee_id = 'legal' WHERE employee_id = 'nova'"
        ),
    ]
