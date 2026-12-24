# Hermsgx 后端

FastAPI 后端：**平台数字员工（Hermes 底座）+ 法律助手（LangGraph 定制化员工）** 双运行时。两条运行时互不依赖，依赖边界：`shared/` 不反向依赖 `app/` / `employees/` / `core/`，LangGraph / LangChain 仅允许出现在 `employees/legal/` 内。

## 架构概览

### 目录分层（当前实现）

| 层 | 目录 | 职责 |
| --- | --- | --- |
| 表面层 | `app/`（目标 `apps/api/`） | `main.py` 入口；`api/` 路由（auth/chat/employees/graphclaw/memory）；`services/`（chat/employees/graphclaw/audit） |
| 调度层 | `core/` | `registry.py`（EmployeeRegistry + `default_registry`）；`session.py`；`orchestrator.py`（阶段 4 预留） |
| 员工层 | `employees/` | `nova.py`（Hermes 底座，`ask` / `ask_stream`）；`legal/`（LangGraph 法律助手，自包含） |
| 侧轨 | `shared/` | 平台基建：配置/依赖/DB/Redis/异常/验证码/限流/护栏/记忆/模型与迁移 |

### 请求处理流程

```
POST /api/v1/chat/stream
  → resolve_employee(user, employee_id)            # 缺省/未知回落 legal
  → ensure_session(session_id, user, employee_id)  # 会话归属落库（不随请求改写）
  ├─ employee_id != "legal"（数字员工，Hermes 底座）
  │    → compose_hermes_prompt(session, query, history_limit=8)   # 无状态单轮：拼最近历史
  │    → load_employee_prompt(user_id, emp_id, system_prompt)     # 人设 + 员工记忆 + 租户记忆
  │    → employees/nova.py: ask_stream(...)                       # Hermes AIAgent（每请求新建）
  │    → record_messages(...)                                     # 消息落库
  │    → SSE: session_id → stage → content×N → stage(done) → [DONE]
  └─ employee_id == "legal"（法律助手，LangGraph）
       → employees/legal/api/chat.py: stream_legal
       → SSE: session_id → stage / content / revision / interrupt / meta / sources / usage → [DONE]
```

法律助手工作流：`intent_recognition → check_intent(HITL#1) → info_gathering(HITL#2) → router →`
`qa/search: domain_supervisor → specialist×N → combiner → retrieval_subgraph(ReAct) → qa_generation → quality_gate → final_output`
或 `document: document_generation → final_output`。

HITL 中断通过 `POST /api/v1/chat/resume` 恢复；故障/断线通过 `POST /api/v1/chat/continue` 续跑（`GET /api/v1/chat/sessions/{id}/pending` 探测）。

### 核心模块与文件

| 模块 | 文件 | 说明 |
| --- | --- | --- |
| 应用入口 | `app/main.py` | lifespan：`init_db` → GraphClaw seed → 缓存探测 → `init_legal_infra`（legal 钩子：向量库/checkpoint/store/LangSmith/检索预热）；8 组路由挂载 `/api/v1` |
| 认证 | `app/api/auth.py`、`shared/utils/{captcha,security}.py` | 图形验证码 + 注册/登录（JWT） |
| 聊天路由 | `app/api/chat.py` | 分流、SSE、HITL 恢复/续跑、会话 CRUD（重命名/置顶 `PATCH /sessions/{id}`、删除写审计） |
| 员工管理 | `app/api/employees.py`、`app/services/employees.py` | 数字员工 CRUD、系统提示词、快捷问题（≤6 条 × 60 字，创建/复制可携带）、`resolve_employee`、删除级联清理+审计 |
| 对话服务 | `app/services/chat.py` | 会话归属、消息落库、Hermes 流式回答与记忆注入 |
| 记忆中心 | `app/api/memory.py`、`shared/memory/service.py` | 员工记忆/租户记忆（PG 表 `platform_memories`；支持增/改/删）/短期记忆 |
| 审计 | `app/services/audit.py`、`shared/models/audit.py` | `employee.delete` / `session.delete` 同事务落 `audit_logs` |
| GraphClaw | `app/api/graphclaw.py`、`app/services/graphclaw.py`、`shared/models/graphclaw.py` | 技能连接器 + **自动化**持久化 CRUD + 执行历史（`GET /tasks/{id}/history`）；首启幂等 seed（8 技能 + 3 自动化 + 示例历史） |
| 法律助手 | `employees/legal/` | agents（workflow/intent/retrieval/qa/document/human_loop/supervisor）、rag、llm（checkpoint/model_client/usage_tracker 回调）、config、lifecycle、models、api、services、tools、adapter |
| 平台基建 | `shared/config.py`、`shared/db/`、`shared/cache/`、`shared/exceptions/`、`shared/llm/` | 配置、Tortoise、Redis 缓存、RFC 9457 异常、限流/护栏/通用计量（框架无关，无 langchain/langgraph） |
| Hermes 底座 | `employees/nova.py` | `create_agent` / `ask` / `ask_stream`；`skip_memory=True`、`enabled_toolsets=[]`（最小对话） |

### 数据模型与迁移

模型注册于 `shared/db/database.py` 的 `MODEL_MODULES`：

- `shared/models/user.py` — 用户
- `shared/models/chat.py` — `ChatSession`（`employee_id` 归属员工、`title`/`pinned` 重命名与置顶）/ `ChatMessageRecord`
- `shared/models/employee.py` — `PlatformEmployee`（`system_prompt`、`quick_prompts`）
- `shared/models/audit.py` — `AuditLog`
- `shared/models/memory.py` — `PlatformMemory`（平台员工记忆/租户记忆）
- `shared/models/graphclaw.py` — `GraphClawSkill` / `GraphClawTask` / `GraphClawTaskRun`（执行历史）
- `employees/legal/models/` — `case` / `document` / `law` / `eval_dataset`

迁移目录 `shared/models/migrations/`（0001 基线 ~ 0013 平台记忆）：

```bash
cd backend
uv run python -m tortoise -c shared.db.database.TORTOISE_ORM migrate
uv run python -m tortoise -c shared.db.database.TORTOISE_ORM history
```

> 增量变更必须走迁移；`generate_schemas(safe=True)` 仅用于新环境首次建表。

## 环境变量

配置定义在 `shared/config.py` 的 `Settings`，支持 `.env` 文件（示例见 [.env.example](.env.example)）：

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL 连接字符串 | `postgresql://user:password@localhost:5432/legal_db` |
| `REDIS_URL` | Redis 连接字符串 | `redis://localhost:6379/0` |
| `SECRET_KEY` | JWT 签名密钥 | `secret-key`（生产启动校验拒绝默认值） |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` / `LLM_API_BASE` | LLM 配置（数字员工与法律助手共用） | `deepseek` / — / `deepseek-chat` / — |
| `LLM_MAX_CONCURRENCY` / `LLM_RATE_LIMIT_RPM` | 背压并发上限 / 令牌桶限流（次/分，0=禁用） | 16 / 300 |
| `CACHE_ENABLED` / `INTENT_CACHE_TTL` / `RETRIEVAL_CACHE_TTL` | Redis 缓存开关与 TTL（不可达自动降级直连） | True / 86400 / 600 |
| `RAG_TOP_K` / `RAG_SCORE_THRESHOLD` / `RERANK_ENABLED` | 检索条数 / rerank 阈值 / 重排开关 | 5 / 0.05 / True |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `EMBEDDING_DIMENSION` | Embedding 配置 | `huggingface` / `BAAI/bge-small-zh` / 512 |
| `HISTORY_CHAR_BUDGET` / `SUMMARY_TRIGGER_CHARS` / `SUMMARY_MAX_CHARS` | Context 裁剪与摘要压缩 | 6000 / 2000 / 400 |
| `REFLECTION_ENABLED` / `REFLECTION_MAX_ROUNDS` / `REFLECTION_SCORE_THRESHOLD` | 质量门控 | True / 1 / 0.6 |
| `USER_MEMORY_MAX_COUNT` / `USER_MEMORY_MAX_CHARS` | 记忆条数上限 / 单条字符上限 | 20 / 500 |
| `LANGSMITH_TRACING` / `LANGSMITH_ENDPOINT` / `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` | LangSmith 追踪（法律专属，`employees/legal/config.py` 读取，`init_legal_infra` 注入环境变量） | True / 官方端点 / — / `legal` |

完整配置项见 [shared/config.py](shared/config.py)。

## 法律助手 RAG 检索管线

```
用户查询 → 向量检索（Chroma）+ BM25 关键词检索（jieba 分词）
  ↓
RRF 融合（Reciprocal Rank Fusion，k=60）
  ↓
BGE-Reranker-v2-m3 精排（CrossEncoder，max_length=256）
  ↓
按 RAG_SCORE_THRESHOLD 过滤（默认 0.05）→ Top-K
```

- 混合检索：向量（语义）+ BM25（关键词），`asyncio.gather` 并行
- filters 过滤：等值 / `$contains` / `$in` / `$neq` / `$year`
- 数据规模：法条 4,310 条（按「条」粒度）+ 典型案例 44 篇；Chroma 约 3,344 chunks

```bash
# 构建案件向量索引
uv run python scripts/build_index.py
```

## 法律助手评估

```bash
# RAGAS 评估（faithfulness / answer_relevancy / context_precision / context_recall）
uv run python scripts/evaluate.py --ragas

# 自定义 LLM Judge（忠实度 / 答案相关性 / 答案正确性 / 上下文相关性）
uv run python scripts/evaluate.py --judge
```

评估数据集：`data/legal_eval_dataset_v3.json`（149 条：100 同源问答 + 35 场景法条问答 + 14 案例事实型）。

## 运行测试

```bash
cd backend
uv run pytest tests -v          # 全量（API 层需 PG，不可达自动 skip）
uv run pytest tests/unit -q     # 单元测试（零外部依赖）
uv run pytest -k graphclaw -v   # 按关键字过滤
```

> 依赖边界目前靠代码评审约束，尚未补充 `tests/unit/test_architecture_boundary.py` 静态边界测试。

## 项目结构

```
backend/
├── app/
│   ├── main.py
│   ├── api/              # auth / chat / employees / graphclaw / memory
│   └── services/         # chat / employees / graphclaw / audit
├── core/                 # registry / session / orchestrator(预留)
├── employees/
│   ├── nova.py           # Hermes 底座
│   └── legal/            # agents / rag / llm / models / api / services / tools / adapter.py
├── shared/               # config / dependencies / db / cache / exceptions / utils / llm / memory / models(+migrations)
├── apps/                 # 空骨架（阶段 3）
├── vendor/hermes-agent/  # Hermes submodule（v0.23.5）
├── scripts/              # 索引/评估/数据管道/诊断
├── tests/                # unit / integration / api
├── data/                 # Chroma + BM25 索引（gitignore）
├── models/               # 本地模型权重（gitignore）
├── Dockerfile
├── pyproject.toml
└── README.md
```
