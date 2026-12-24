# Hermsgx 数字员工平台 — Claude Code 项目指南

## 项目简介

Hermsgx（LegalMind 系）是一个基于 **Hermes 底座 + 自研调度层** 的**数字员工平台**：用户可在工作台「新建员工」并用技能组合装配出自己的数字员工（跑在 Hermes `AIAgent` 上），每个员工有独立会话、系统提示词与快捷问题；平台同时内置一个**法律助手**作为代码开发的「定制化员工」（独立 LangGraph 图编排，提供法律问答、案例检索、文书生成、HITL 中断恢复与长期记忆）。

> 架构基线与迁移清单见 [ARCHITECTURE.md](ARCHITECTURE.md)，施工路线图见 [PLATFORM_ROADMAP.md](PLATFORM_ROADMAP.md)，法律助手优化计划见 [法律助手优化迭代/UPGRADE_PLAN.md](法律助手优化迭代/UPGRADE_PLAN.md)。

## 技术栈

- **后端**：Python >= 3.14, FastAPI, Tortoise ORM, PostgreSQL 16, Redis 7
- **员工底座**：Hermes（`backend/vendor/hermes-agent`，git submodule 锁 **v0.23.5**，editable path 依赖）
- **法律助手**：LangGraph / LangChain / LangSmith（**仅允许出现在 `employees/legal/` 内**）
- **RAG（法律）**：Chroma 向量库, BM25（jieba 分词）, RRF 融合, BGE-Reranker-v2-m3 重排序
- **前端**：Vue 3 (Composition API), Vite 8, Tailwind CSS 4, Pinia, Vue Router 5, Axios, marked, @lucide/vue
- **容器**：Docker Compose（PostgreSQL + Redis，prod profile 含前后端）

## 目录结构

```
hermsgx-platform/
├── docker-compose.yml            # PostgreSQL + Redis（prod profile 含前后端）
├── backend/
│   ├── app/                      # 表面层（目标 apps/api/）
│   │   ├── main.py               # FastAPI 入口 + lifespan（DB/seed/向量库/checkpoint/store/缓存）
│   │   ├── api/                  # auth / chat / employees / graphclaw / memory（平台记忆）
│   │   └── services/             # chat（平台/Hermes 流）/ employees（员工名册）/ graphclaw / audit
│   ├── core/                     # 调度层：registry.py（EmployeeRegistry）/ session.py / orchestrator.py（阶段4 预留）
│   ├── employees/
│   │   ├── nova.py               # Hermes 底座：ask / ask_stream / create_agent（无 LangGraph）
│   │   └── legal/                # 法律助手（纯 LangGraph，自包含）
│   │       ├── agents/           # workflow / intent_agent / retrieval_agent / qa_agent / document_agent / human_loop / supervisor
│   │       ├── rag/              # embeddings / vector_store / retriever / reranker
│   │       ├── llm/              # checkpoint（兼容 re-export）/ context_manager / prompts
│   │       ├── models/           # case / chat / document / law / eval_dataset
│   │       ├── api/              # chat / cases / documents / memory（法律「我的背景」）
│   │       ├── services/         # case_service
│   │       ├── tools/            # search_tool
│   │       └── adapter.py        # astream_events → 统一事件流
│   ├── shared/                   # 平台基建（框架无关；现状偏差见 ARCHITECTURE.md §2.2）
│   │   ├── config.py, dependencies.py
│   │   ├── db/database.py        # Tortoise + MODEL_MODULES + 迁移 CLI
│   │   ├── cache/redis_cache.py
│   │   ├── exceptions/           # RFC 9457 + 错误码 + TraceId 中间件
│   │   ├── utils/                # captcha / security
│   │   ├── llm/                  # checkpoint / model_client / usage_tracker / guardrails / rate_limit
│   │   ├── memory/service.py     # 平台记忆（当前 LangGraph Store，目标 PG platform_memories）
│   │   └── models/               # user / chat / graphclaw / employee / audit + migrations（0001~0011）
│   ├── apps/                     # 仅 __init__.py 占位（阶段3）
│   ├── vendor/hermes-agent/      # Hermes submodule（锁 v0.23.5）
│   ├── scripts/                  # 索引构建 / 评估 / 数据管道 / 诊断脚本
│   └── tests/                    # unit / integration / api
├── frontend/
│   └── src/
│       ├── api/                  # client / chat / employees / graphclaw / memory / cases / documents
│       ├── components/           # AppIcon / ConfirmDialog / EmployeeCreateModal / TaskComposer / ThemeToggle / UserBackgroundPanel
│       │   └── chat/             # ChatInput / ChatMessage / ChatSidebar / InterruptCard
│       ├── views/                # AgentWorkspace / EmployeeLibrary / EmployeeDetail / GraphClaw / MemoryManage / Employees
│       │                         # Home / Chat / LegalMemory / CaseSearch / DocumentGenerate / Login / Register / Workbench(旧,未挂路由)
│       ├── stores/               # auth.js / chat.js
│       ├── constants/            # avatars.js / taskOptions.js
│       ├── router/index.js
│       └── style.css             # 明/暗主题 + legal-theme 变量
└── 法律助手优化迭代/             # UPGRADE_PLAN.md 等内部文档
```

## 核心架构

### 两条员工运行时（互不依赖）

| 维度 | 数字员工（Hermes 底座） | 定制化员工（法律助手） |
| --- | --- | --- |
| 来源 | `platform_employees`（用户新建，技能装配） | 代码注册 `_BUILTIN_META["legal"]`（只进员工名册，入口 `/legal`） |
| 运行时 | `employees/nova.py` → Hermes `AIAgent`（每次调用新建实例） | `employees/legal/` → LangGraph 图 |
| 路由 | `app/api/chat.py`：`employee_id != "legal"` → `app/services/chat.py:stream_hermes_employee` | `employee_id == "legal"` → 惰性委托 `employees/legal/api/chat.py:stream_legal` |
| 记忆 | `shared/memory/service.py`：员工记忆 `("employee_memories", user_id, employee_id)` + 租户记忆 `("tenant_memories", user_id)` | `("memories", user_id)`（`employees/legal/api/memory.py`） |
| 提示词 | `system_prompt`（员工详情手动维护，空则走 `employees/nova.py` 默认人设）+ 记忆注入；`quick_prompts` 仅空态展示 | LangGraph prompts / workflow |
| 会话状态 | `ChatSession`/`ChatMessageRecord`；Hermes 无状态单轮，`compose_hermes_prompt` 拼最近 8 条 | LangGraph checkpoint（thread_id）+ 同左落库 |

### 关键接口

- 聊天：`POST /api/v1/chat/send`（法律非流式）、`/chat/stream`（统一 SSE）、`/chat/resume`（HITL 恢复）、`/chat/continue`（崩溃续跑）、`GET /chat/sessions?employee_id=`、`GET /chat/sessions/{id}/messages`、`DELETE /chat/sessions/{id}`（写审计 `session.delete`）、`GET /chat/sessions/{id}/pending`
- 员工：`GET/POST /api/v1/employees`、`GET/PATCH/DELETE /api/v1/employees/{id}`（含 `system_prompt`、`quick_prompts`；删除员工同事务级联删会话/消息并写审计 `employee.delete`）
- 平台记忆：`GET /api/v1/memory/employees`、`/memory/employee/{id}`、`/memory/tenant`、`/memory/short-term`
- 法律记忆（我的背景）：`GET/POST /api/v1/memory`、`DELETE /api/v1/memory/{key}`
- GraphClaw：`/api/v1/graphclaw/skills`、`/api/v1/graphclaw/tasks`（自动化持久化 CRUD，不真正调度）、`/api/v1/graphclaw/tasks/{id}/history`（每个自动化的执行历史）
- 认证：`GET /api/v1/auth/captcha`、`POST /api/v1/auth/register`、`POST /api/v1/auth/login`

### 法律助手工作流（不变）

```
START → intent_recognition → check_intent(HITL#1) → info_gathering(自循环追问≤3轮, HITL#2)
  → router
  ├── qa/search: domain_supervisor → specialist×N(Send 并行) → combiner
  │     → retrieval_subgraph(ReAct) → qa_generation → quality_gate(不通过→带反馈重试) → final_output
  └── document: document_generation → final_output
→ END
```

### 前端路由

`/` → `AgentWorkspace`（子路由 `/graphclaw`、`/employees`、`/employees/:employeeId`、`/agents`、`/memory`）；`/legal`、`/legal/chat`、`/legal/memory`；`/login`、`/register`、`/documents`、`/cases`；旧 `/chat/:sessionId?` 重定向到工作台。

## 启动方式

```bash
# 启动基础设施（PostgreSQL + Redis）
docker compose up -d

# 后端（在 backend/ 目录下）
cd backend
uv run uvicorn app.main:app --port 8000

# 前端（在 frontend/ 目录下）
cd frontend
pnpm dev
```

## 数据库迁移

```bash
cd backend
uv run python -m tortoise -c shared.db.database.TORTOISE_ORM migrate
```

- 迁移位于 `backend/shared/models/migrations/`（当前 0001~0011）；模型注册在 `shared/db/database.py` 的 `MODEL_MODULES`。
- 增量变更必须走迁移；`generate_schemas(safe=True)` 仅用于新环境首次建表。

## 文档管理规则（必须遵守）

详见 `.claude/project_rules.md`（与 `.trae/rules/project_rules.md` 同步）。核心：项目有两份核心文档，用途严格区分：

- **`UPGRADE_PLAN.md`**（改造计划）：待做功能规划 + 概念讲解 + 参考资料；完成的功能项标记 ✅ 并保留原文
- **`优化项目.md`**（执行日志）：已完成功能/Bug 修复（附文件引用与根因）+【待做】条目，极简风格

完成一个功能或修复 Bug 时，两份文档都要按 `project_rules.md` 中的同步规则表更新；同时检查 ARCHITECTURE.md、PLATFORM_ROADMAP.md、README.md、CHANGELOG.md、backend/README.md、frontend/README.md 是否需要同步。

## 代码规范

- 采用中文注释，与现有代码风格一致
- API 路由 tags 使用中文（如 `tags=["认证"]`）
- Python 使用 `uv` 管理依赖，配置文件为 `pyproject.toml`
- 前端使用 Vue 3 `<script setup>` 组合式 API
- 提交规范遵循 Conventional Commits（见 CONTRIBUTING.md）
- 架构边界：`shared/` 不得 import `app/`/`employees/`/`core/`；`employees/nova.py`、`app/services/chat.py`、`shared/memory/`、`shared/llm/` 不得新增 LangGraph/LangChain import；`app/api/chat.py` 对 legal 只允许函数内惰性导入（当前遗留偏差与迁移清单见 ARCHITECTURE.md §2.2 / §7）

### LangGraph/LangChain 代码规范（法律助手内）

- async 函数中禁止同步阻塞调用，CPU 密集型操作用 `asyncio.to_thread` 包装
- 循环节点必须有退出条件（如 `MAX_ROUNDS` 常量），防止无限循环
- interrupt 数据结构必须兼容前端 `InterruptCard.vue` 的 `{"type": ..., "question": ...}` 格式
- 子图状态用 `TypedDict` 定义，内部字段不暴露给主图
- 条件边路径函数返回值应为节点名本身，避免冗余 path_map 映射

## 常用命令

```bash
# 运行后端测试
cd backend && uv run pytest tests -v

# 只跑单元测试（零外部依赖）
cd backend && uv run pytest tests/unit -q

# 前端构建检查
cd frontend && pnpm build

# 构建向量索引
cd backend && uv run python scripts/build_index.py

# RAGAS 评估
cd backend && uv run python scripts/evaluate.py --ragas

# 自定义 LLM Judge 评估
cd backend && uv run python scripts/evaluate.py --judge

# 法条增量补充
cd backend && uv run python scripts/supplement_laws.py
```
