<p align="center">
  <img src="frontend/src/assets/hero.png" alt="Hermsgx" width="400"/>
</p>

<h1 align="center">Hermsgx · 数字员工平台</h1>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.14+-blue?logo=python" alt="Python 3.14+"/>
  <img src="https://img.shields.io/badge/FastAPI-0.136+-009688?logo=fastapi" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Vue_3-3.5-4FC08D?logo=vue.js" alt="Vue 3"/>
  <img src="https://img.shields.io/badge/LangGraph-1.2-FF6F00" alt="LangGraph"/>
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License"/>
  <a href="https://github.com/17844yhs/hermsgx-platform/actions/workflows/ci.yml"><img src="https://github.com/17844yhs/hermsgx-platform/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
</p>

<p align="center">
  Hermes 底座 + 自研调度层的数字员工平台：用户可新建并装配自己的数字员工（工作台多员工对话、系统提示词、快捷问题、三层记忆中心、GraphClaw 自动化/技能目录），内置一个独立 LangGraph 编排的法律助手作为定制化员工。
</p>

---

## ✨ 功能特性

### 平台能力

- **🧑‍💼 数字员工（Hermes 底座）** — 工作台「新建员工」以技能组合装配员工（名称/职责/头像/技能），对话 `POST /api/v1/chat/stream` 按 `employee_id` 分流，数字员工跑在 Hermes `AIAgent` 上；每轮无状态调用由服务端拼接最近历史
- **🗂️ 工作台** — 左栏 = 员工列表（置顶/详情/删除）+ 当前员工会话（今天/昨天/近 7 天/更早分组、关键词搜索、删除），主区真实对话；员工库页支持搜索/卡片浏览；空态支持自定义快捷问题
- **📝 员工详情** — 基础信息（名称/职责/头像）与**系统提示词**手动维护（空则使用 Nova 默认人设；新建员工不再自动拼接人设），支持配置空态快捷问题（≤6 条 × 60 字，去重）
- **🧠 记忆中心** — 三层记忆：员工记忆（按员工分组，手动维护）、租户记忆（账号级、跨员工共享）、短期记忆（会话近期消息，只读）；对话时员工记忆 + 租户记忆注入 system prompt
- **🕸️ GraphClaw** — 技能连接器（Skill/MCP/Tool/Plugin）与**自动化**（工具栏筛选 + 卡片网格 + 新建表单 + 每条自动化的执行历史：状态/摘要/耗时/执行时间）持久化 CRUD；首次启动幂等写入 8 条技能 + 3 条示例自动化 + 示例历史（当前不真正调度 cron）
- **🧾 操作审计** — 删除员工 / 删除会话等不可逆操作同事务写入 `audit_logs`（动作、对象快照、详情、操作人、时间）
- **🎨 深浅色主题** — 太阳/月亮切换，挂载前初始化 `data-theme` 防暗色首帧闪白
- **🔐 认证与安全** — JWT 身份认证；登录/注册图形验证码（一次性消费、错码即焚、IP 频控 + 失败锁定）；RFC 9457 统一错误体系 + TraceId 中间件

### 法律助手（定制化员工，`/legal`）

- **💬 智能法律问答** — LangGraph 多 Agent 工作流：意图识别 → HITL 确认 → 信息收集 → 领域专家并行 (Send) → ReAct 检索子图 → 回答生成 → 质量门控重试
- **🔍 案例检索 / 📝 法律文书生成** — 语义向量 + BM25 混合检索 + RRF + BGE-Reranker 重排；文书生成支持模板与流式输出
- **🤝 Human-in-the-Loop** — 意图确认、多轮追问、检索质量不足三个检查点（LangGraph `interrupt`），支持 `/chat/resume` 恢复与 `/chat/continue` 崩溃续跑
- **🧠 我的背景** — 法律员工独立长期记忆（`("memories", user_id)`），用户手动维护，注入问答上下文
- **💰 Token 用量追踪** — Callback 采集 + ContextVar 请求级归集 + SSE `usage` 事件 + `chat_messages.usage` 落库
- **🛡️ 容灾与可观测** — 主/备 DeepSeek fallback 链、Redis 意图/检索缓存（熔断降级）、Embedding L1 LRU 缓存、背压并发 + 令牌桶限流、LangSmith 全链路追踪、TTFT/queue_ms/elapsed_ms 延迟打点
- **📊 评估体系** — RAGAS 4 指标 + 自定义 LLM Judge；149 条标注数据集

## 🏗️ 架构总览

```mermaid
flowchart TB
    subgraph 表面层["表面层 app/（目标 apps/api/）"]
        API["FastAPI 路由 · SSE · 认证 · 员工分流"]
    end
    subgraph 调度层["调度层 core/"]
        REG["EmployeeRegistry / SessionManager"]
    end
    subgraph 员工层["员工层 employees/"]
        NOVA["nova.py<br/>Hermes 底座（数字员工）"]
        LEGAL["legal/<br/>LangGraph 法律助手"]
    end
    subgraph 底座["底座 vendor/hermes-agent"]
        HERMES["Hermes AIAgent"]
    end
    subgraph 侧轨["侧轨 shared/（框架无关平台基建）"]
        SH["config / db / cache / exceptions / utils<br/>llm / memory / models"]
    end
    API --> REG
    REG --> NOVA --> HERMES
    REG --> LEGAL
    API --> SH
    NOVA --> SH
    LEGAL --> SH
```

- 两条员工运行时互不依赖；`app/api/chat.py` 按 `employee_id` 分流（`legal` 惰性委托法律图，其余走 Hermes）。
- 依赖边界：`shared/` 不反向依赖 `app/` / `employees/` / `core/`；LangGraph / LangChain 仅允许出现在 `employees/legal/` 内（历史遗留的 `shared/llm/` 设施仍在逐步收口）。

### 法律助手工作流

```mermaid
flowchart TD
    A[用户提问] --> B[意图识别<br/>Structured Output]
    B --> C{意图确认 HITL<br/>置信度 < 0.8 澄清}
    C --> D[信息收集<br/>自循环追问 ≤ 3 轮]
    D --> E{意图路由}
    E -->|咨询/检索| F[ReAct 检索子图<br/>agent → tools → evaluate → finish]
    F --> G[QA 生成<br/>LCEL 管道 + 流式输出]
    G --> H{Self-Reflection<br/>质量门控}
    H -->|不通过| G
    H -->|通过/降级放行| I[最终输出]
    E -->|文书| J[文书生成] --> I
    F -->|纯检索| I
```

## 🛠️ 技术栈

| 后端                   | 前端                    | 基础设施          |
| ---------------------- | ----------------------- | ----------------- |
| Python 3.14+           | Vue 3 (Composition API) | PostgreSQL 16     |
| FastAPI                | Vite 8                  | Redis 7           |
| Tortoise ORM           | Tailwind CSS 4          | Docker Compose    |
| Hermes AIAgent（submodule） | Pinia 状态管理     | Chroma 向量数据库 |
| LangChain / LangGraph（仅法律助手） | Vue Router 5 | LangSmith 追踪 |
| JWT (python-jose)      | Axios / marked / @lucide/vue | —           |
| BGE-Reranker-v2-m3     | —                       | —                 |

## 🚀 快速开始

### 前置条件

- Python >= 3.14（[安装 uv](https://docs.astral.sh/uv/getting-started/installation/)）
- Node.js >= 18 + pnpm
- Docker & Docker Compose（用于启动数据库）

### 1. 克隆项目（含 Hermes submodule）

```bash
git clone --recurse-submodules https://github.com/17844yhs/hermsgx-platform.git
cd hermsgx-platform
```

### 2. 启动基础设施

```bash
docker compose up -d
```

此命令启动 PostgreSQL 16 和 Redis 7，并创建 `legal_db` 数据库。

### 3. 启动后端

```bash
cd backend

# 创建环境变量文件（将 .env.example 复制为 .env 并填写配置）
cp .env.example .env

# 安装依赖
uv sync

# 执行数据库迁移
uv run python -m tortoise -c shared.db.database.TORTOISE_ORM migrate

# 启动开发服务器
uv run uvicorn app.main:app --port 8000
```

API 文档：启动后访问 [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. 启动前端

```bash
cd frontend

# 安装依赖
pnpm install

# 启动开发服务器
pnpm dev
```

前端页面：启动后访问 [http://localhost:5173](http://localhost:5173)

### 生产部署（Docker 全栈，可选）

```bash
# 1. 准备后端环境变量
cp backend/.env.example backend/.env   # 填写 LLM_API_KEY 等

# 2. 构建并启动全栈（postgres → backend → frontend 依赖顺序自动编排）
docker compose --profile prod up -d --build

# 3. 首次部署需构建向量索引（在宿主机或进容器执行一次）
cd backend && uv run python scripts/build_index.py
```

- 访问入口：`http://localhost`（nginx 托管前端 + `/api` 反向代理后端，SSE 已关闭缓冲）
- 数据卷：`backend/data`（Chroma + BM25 索引）、`backend/models`（Embedding 模型）挂载自宿主机

### 5. 构建向量索引 / 运行评估（可选）

```bash
cd backend
uv run python scripts/build_index.py        # 构建向量索引
uv run python scripts/evaluate.py --ragas   # RAGAS 评估
uv run python scripts/evaluate.py --judge   # 自定义 LLM Judge 评估
```

---

## 📁 项目结构

```
hermsgx-platform/
├── docker-compose.yml              # PostgreSQL + Redis（prod profile 含前后端容器）
├── backend/
│   ├── app/                        # 表面层：入口 + 平台级路由/服务
│   │   ├── main.py                 # FastAPI 入口（lifespan 启停）
│   │   ├── api/                    # auth / chat / employees / graphclaw / memory
│   │   └── services/               # chat / employees / graphclaw / audit
│   ├── core/                       # 调度层：registry / session / orchestrator(预留)
│   ├── employees/
│   │   ├── nova.py                 # Hermes 底座（ask / ask_stream）
│   │   └── legal/                  # 法律助手（LangGraph 图、RAG、模型、API、工具、adapter）
│   ├── shared/                     # 平台基建：config/db/cache/exceptions/utils/llm/memory/models
│   │   └── models/migrations/      # 迁移 0001~0011
│   ├── vendor/hermes-agent/        # Hermes submodule（锁 v0.23.5）
│   ├── scripts/                    # 索引构建 / 评估 / 数据管道 / 诊断
│   ├── tests/                      # unit / integration / api
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── api/                    # API 客户端（client/chat/employees/graphclaw/memory/cases/documents）
│   │   ├── components/             # 通用组件 + components/chat/*（ChatInput/ChatMessage/ChatSidebar/InterruptCard）
│   │   ├── views/                  # AgentWorkspace / EmployeeLibrary / EmployeeDetail / GraphClaw / MemoryManage / Employees
│   │   │                           # Home / Chat / LegalMemory / CaseSearch / DocumentGenerate / Login / Register
│   │   ├── stores/                 # Pinia（auth / chat）
│   │   ├── constants/              # avatars / taskOptions
│   │   └── router/                 # Vue Router 路由
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── CHANGELOG.md
├── CONTRIBUTING.md
└── README.md
```

## 📡 API 概览（前缀 `/api/v1`）

| 路径 | 方法 | 说明 |
| --- | --- | --- |
| `/health` | GET | 健康检查 |
| `/auth/captcha` | GET | 获取图形验证码 |
| `/auth/register` / `/auth/login` | POST | 注册 / 登录（返回 JWT） |
| `/employees` | GET / POST | 全量员工（定制化 + 数字员工） / 新建数字员工 |
| `/employees/{id}` | GET / PATCH / DELETE | 员工详情（含系统提示词/快捷问题） / 更新 / 删除（含级联清理与审计） |
| `/chat/send` | POST | 发送消息（非流式，法律图） |
| `/chat/stream` | POST | 发送消息（SSE 流式，按 `employee_id` 分流） |
| `/chat/resume` | POST | 恢复 HITL 中断的会话（法律图） |
| `/chat/continue` | POST | 崩溃/断线续跑（法律图） |
| `/chat/sessions` | GET | 会话列表（可按 `employee_id` 过滤） |
| `/chat/sessions/{id}/pending` | GET | 探测是否有待恢复的图执行 |
| `/chat/sessions/{id}/messages` | GET | 获取会话消息 |
| `/chat/sessions/{id}` | DELETE | 删除会话（写审计） |
| `/memory/employees` | GET | 员工记忆批量分组（`ids=a,b`） |
| `/memory/employee/{id}` | GET / POST | 单员工记忆读取 / 添加 |
| `/memory/employee/{id}/{key}` | DELETE | 删除某员工的一条记忆 |
| `/memory/tenant` | GET / POST | 租户记忆 |
| `/memory/tenant/{key}` | DELETE | 删除一条租户记忆 |
| `/memory/short-term` | GET | 短期记忆（只读近期消息） |
| `/memory` / `/memory/{key}` | GET / POST / DELETE | 法律员工「我的背景」（旧单层记忆） |
| `/documents/generate` / `/documents/generate/stream` / `/documents/templates` | POST / GET | 法律文书生成 / 模板 |
| `/cases/search` / `/cases/{id}` | GET | 案例检索 / 详情 |
| `/graphclaw/skills` / `/graphclaw/skills/{id}` | GET / POST / PATCH / DELETE | 技能连接器 CRUD |
| `/graphclaw/tasks` / `/graphclaw/tasks/{id}` | GET / POST / PATCH / DELETE | 自动化 CRUD（持久化，不真正调度） |
| `/graphclaw/tasks/{id}/history` | GET | 某条自动化的执行历史（按执行时间倒序） |

## 🧪 测试

```bash
cd backend
uv run pytest tests -v        # 全量（API 层需 PostgreSQL，不可达时自动 skip）
uv run pytest tests/unit -q   # 单元测试（零外部依赖）
```

后端测试分层：

- `tests/unit/` — 纯逻辑白盒单测（限流、背压、缓存、验证码、上下文裁剪、用量聚合、QA 消息组装、registry 等）
- `tests/integration/test_workflow_graph.py` — 法律图逻辑（MemorySaver + Fake LLM/检索/checkpoint）
- `tests/api/` — HTTP 契约/认证/SSE/GraphClaw（独立测试库，PG 不可达自动 skip）

## 📊 评估指标（法律检索/问答，历史实测）

| 指标 | 数值 |
| --- | --- |
| RAGAS Context Recall | 0.90 |
| RAGAS Answer Relevancy | 0.95 |
| 自定义评估 答案相关性 | 0.94 |
| 自定义评估 忠实度 | 0.82 |
| 检索 Hit@5 / MRR@5（20 条场景问答子集） | 90% / 0.875 |

压测脚本与报告见 [loadtest/README.md](loadtest/README.md)。

## 🤝 参与贡献

欢迎提交 Issue 与 Pull Request，开发流程、提交规范与自检清单见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 📄 许可证

本项目基于 [MIT License](LICENSE) 开源。
