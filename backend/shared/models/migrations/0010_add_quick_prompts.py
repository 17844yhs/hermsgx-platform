from tortoise import fields, migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    """员工新增「空态快捷问题」字段（员工详情里自行配置）。

    存量员工没有配置快捷问题，空态不再自带默认问题；三步走（加可空列 → 回填空数组
    → 收紧为 NOT NULL），避免存量行因 NOT NULL 失败。
    """

    dependencies = [('models', '0009_clear_auto_system_prompt')]

    initial = False

    operations = [
        ops.AddField(
            model_name='PlatformEmployee',
            name='quick_prompts',
            field=fields.JSONField(
                null=True,
                default=list,
                description='空态快捷问题列表',
            ),
        ),
        ops.RunSQL(
            sql="UPDATE platform_employees SET quick_prompts = '[]' WHERE quick_prompts IS NULL"
        ),
        ops.AlterField(
            model_name='PlatformEmployee',
            name='quick_prompts',
            field=fields.JSONField(
                default=list,
                description='空态快捷问题列表',
            ),
        ),
    ]
