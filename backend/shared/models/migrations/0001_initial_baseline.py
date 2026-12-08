from tortoise import migrations
from tortoise.migrations import operations as ops
from orjson import loads
from tortoise.fields.base import OnDelete
from tortoise.fields.data import JSON_DUMPS
from uuid import uuid4
from tortoise import fields

class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateModel(
            name='Case',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('title', fields.CharField(description='案例标题', max_length=500)),
                ('case_number', fields.CharField(null=True, unique=True, description='案号', max_length=100)),
                ('court', fields.CharField(null=True, description='审理法院', max_length=200)),
                ('case_type', fields.CharField(null=True, description='案件类型', max_length=50)),
                ('judgment_date', fields.DateField(null=True, description='裁判日期')),
                ('summary', fields.TextField(null=True, description='裁判要旨/摘要', unique=False)),
                ('content', fields.TextField(null=True, description='裁判全文', unique=False)),
                ('laws', fields.JSONField(null=True, description='引用法条列表', encoder=JSON_DUMPS, decoder=loads)),
                ('case_tags', fields.JSONField(null=True, description='案例标签', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
                ('updated_at', fields.DatetimeField(description='更新时间', auto_now=True, auto_now_add=False)),
            ],
            options={'table': 'cases', 'app': 'models', 'pk_attr': 'id', 'table_description': '案例模型'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='EvalRun',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('run_name', fields.CharField(description="评估名称，如 'baseline_v1'", max_length=200)),
                ('total_samples', fields.IntField(default=0, description='样本总数')),
                ('avg_faithfulness', fields.FloatField(null=True, description='平均忠实度')),
                ('avg_answer_relevancy', fields.FloatField(null=True, description='平均答案相关性')),
                ('avg_answer_correctness', fields.FloatField(null=True, description='平均答案正确性')),
                ('avg_context_relevancy', fields.FloatField(null=True, description='平均上下文相关性')),
                ('config', fields.JSONField(null=True, description='评估配置（模型、top_k等）', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'eval_runs', 'app': 'models', 'pk_attr': 'id', 'table_description': '评估运行记录 — 每次跑评估生成一条'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='EvalSample',
            fields=[
                ('id', fields.CharField(primary_key=True, unique=True, db_index=True, description='样本ID，如 qa_001', max_length=50)),
                ('question', fields.TextField(description='测试问题', unique=False)),
                ('ground_truth', fields.TextField(description='标准答案（ground truth）', unique=False)),
                ('category', fields.CharField(null=True, description='法律类别', max_length=50)),
                ('difficulty', fields.CharField(null=True, description='难度等级', max_length=20)),
                ('relevant_law_ids', fields.JSONField(null=True, description='相关法条ID列表', encoder=JSON_DUMPS, decoder=loads)),
                ('relevant_case_ids', fields.JSONField(null=True, description='相关案例ID列表', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'eval_samples', 'app': 'models', 'pk_attr': 'id', 'table_description': '评估样本 — 测试集中的每条问题 + 标准答案'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='EvalResult',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('run', fields.ForeignKeyField('models.EvalRun', source_field='run_id', description='所属评估运行', db_constraint=True, to_field='id', related_name='results', on_delete=OnDelete.CASCADE)),
                ('sample', fields.ForeignKeyField('models.EvalSample', source_field='sample_id', description='所属评估样本', db_constraint=True, to_field='id', related_name='results', on_delete=OnDelete.CASCADE)),
                ('retrieved_contexts', fields.JSONField(null=True, description='检索到的上下文（标题列表）', encoder=JSON_DUMPS, decoder=loads)),
                ('generated_answer', fields.TextField(null=True, description='LLM 生成的答案', unique=False)),
                ('faithfulness', fields.FloatField(null=True, description='忠实度 0-1')),
                ('answer_relevancy', fields.FloatField(null=True, description='答案相关性 0-1')),
                ('answer_correctness', fields.FloatField(null=True, description='答案正确性 0-1')),
                ('context_relevancy', fields.FloatField(null=True, description='上下文相关性 0-1')),
                ('judge_reasoning', fields.JSONField(null=True, description='LLM Judge 的评分理由', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'eval_results', 'app': 'models', 'pk_attr': 'id', 'table_description': '评估结果 — 每条样本的详细得分'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='Law',
            fields=[
                ('id', fields.CharField(primary_key=True, unique=True, db_index=True, description='法条ID，如 law_001', max_length=50)),
                ('title', fields.CharField(description='法条标题', max_length=200)),
                ('content', fields.TextField(description='法条全文', unique=False)),
                ('source', fields.CharField(null=True, description='数据来源', max_length=200)),
                ('category', fields.CharField(null=True, description='法律类别', max_length=50)),
                ('keywords', fields.JSONField(null=True, description='关键词列表', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'laws', 'app': 'models', 'pk_attr': 'id', 'table_description': '法律法规模型 — 存储法条全文，供 RAG 检索和评估使用'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='User',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True)),
                ('username', fields.CharField(unique=True, description='用户名', max_length=100)),
                ('email', fields.CharField(unique=True, description='邮箱', max_length=200)),
                ('hashed_password', fields.CharField(description='密码', max_length=255)),
                ('is_active', fields.BooleanField(default=True, description='是否激活')),
                ('nickname', fields.CharField(null=True, description='昵称', max_length=100)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
                ('updated_at', fields.DatetimeField(description='更新时间', auto_now=True, auto_now_add=False)),
            ],
            options={'table': 'users', 'app': 'models', 'pk_attr': 'id', 'table_description': '用户模型'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='ChatSession',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('user', fields.ForeignKeyField('models.User', source_field='user_id', db_constraint=True, to_field='id', related_name='chat_sessions', on_delete=OnDelete.CASCADE)),
                ('session_id', fields.CharField(unique=True, description='会话ID', max_length=100)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'chat_sessions', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='ChatMessageRecord',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True, description='主键ID')),
                ('chat_session', fields.ForeignKeyField('models.ChatSession', source_field='chat_session_id', description='关联聊天会话', db_constraint=True, to_field='id', related_name='messages', on_delete=OnDelete.CASCADE)),
                ('role', fields.CharField(description='消息角色（user/assistant）', max_length=20)),
                ('content', fields.TextField(description='消息内容', unique=False)),
                ('meta', fields.JSONField(null=True, description='回答元数据（summary/risk_level/applicable_laws，仅 assistant 消息）', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
            ],
            options={'table': 'chat_messages', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='GeneratedDocument',
            fields=[
                ('id', fields.UUIDField(primary_key=True, default=uuid4, unique=True, db_index=True, description='主键ID')),
                ('user', fields.ForeignKeyField('models.User', source_field='user_id', description='关联用户', db_constraint=True, to_field='id', related_name='documents', on_delete=OnDelete.CASCADE)),
                ('title', fields.CharField(null=True, description='文书标题', max_length=200)),
                ('document_type', fields.CharField(null=True, description='文书类型', max_length=50)),
                ('content', fields.TextField(null=True, description='文书内容', unique=False)),
                ('params', fields.JSONField(null=True, description='生成参数', encoder=JSON_DUMPS, decoder=loads)),
                ('doc_references', fields.JSONField(null=True, description='引用文书/参考资料', encoder=JSON_DUMPS, decoder=loads)),
                ('created_at', fields.DatetimeField(description='创建时间', auto_now=False, auto_now_add=True)),
                ('updated_at', fields.DatetimeField(description='更新时间', auto_now=True, auto_now_add=False)),
            ],
            options={'table': 'generated_documents', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
    ]
