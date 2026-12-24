from tortoise import migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """员工系统提示词改为「员工详情」里手动配置。

    旧版新建员工时把名称/职责/技能自动拼进 system_prompt；这里清掉那批自动生成的
    提示词（提示词为空时 Hermes 走默认通用人设），避免名称/描述继续被塞进提示词。
    用户之后在详情页保存的自定义提示词不受影响。
    """

    dependencies = [('models', '0008_add_audit_log')]

    initial = False

    operations = [
        ops.RunSQL(
            sql=(
                "UPDATE platform_employees SET system_prompt = '' "
                "WHERE system_prompt LIKE '你是 Hermesgx 平台上的数字员工%'"
            )
        ),
    ]
