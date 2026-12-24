# Hermsgx 前端

基于 **Vue 3 + Vite + Tailwind CSS 4** 的数字员工平台前端：左侧工作台（数字员工 + 会话）+ 法律助手界面（`/legal` 系列）+ 员工库/员工详情/记忆中心/GraphClaw/案例检索/文书生成。

## 技术栈

| 技术 | 用途 |
| --- | --- |
| Vue 3 (Composition API) | UI 框架 |
| Vite 8 | 构建工具 |
| Tailwind CSS 4 | 样式框架 |
| Pinia | 全局状态管理 |
| Vue Router 5 | 路由管理 |
| Axios | HTTP 客户端 |
| marked | Markdown 渲染 |
| @lucide/vue | 图标 |

## 路由

| 路径 | 视图 | 说明 |
| --- | --- | --- |
| `/` | `AgentWorkspace.vue` | 工作台：左栏员工（新建/置顶/详情/删除/员工库入口）+ 当前员工会话（置顶/时间分组 + 搜索 + 重命名/置顶/删除），主区对话；窄屏左栏收成抽屉 |
| `/graphclaw` | `GraphClaw.vue` | 嵌套在工作台内的子视图：技能连接器（新增/编辑/删除/启停）+ **自动化**（工具栏筛选/搜索 + 卡片网格 + 新建/编辑 + 自定义周期 + 每条自动化的执行历史） |
| `/employees` | `EmployeeLibrary.vue` | 员工库：搜索 + 技能筛选 + 排序 + 卡片（复制/详情/删除） |
| `/employees/:employeeId` | `EmployeeDetail.vue` | 员工详情：基础信息（名称/职责/头像）+ 系统提示词（模板）+ 快捷问题，复制一份 / 去对话测试，脏状态保存条 |
| `/agents` | `Employees.vue` | 员工名册：定制化员工（法律员工）卡片入口 `/legal` |
| `/memory` | `MemoryManage.vue` | 记忆中心：员工记忆（按员工分组）/ 短期记忆（只读）/ 租户记忆，均支持搜索、标签筛选与条目编辑 |
| `/legal` | `Home.vue` | 法律员工首页（咨询 / 案例检索 / 文书生成入口） |
| `/legal/chat` | `Chat.vue` | 法律咨询对话（LangGraph 图，HITL 中断恢复 / 继续生成） |
| `/legal/memory` | `LegalMemory.vue` | 法律员工「我的背景」（独立单层记忆） |
| `/cases` | `CaseSearch.vue` | 案例检索 |
| `/documents` | `DocumentGenerate.vue` | 法律文书生成（流式） |
| `/login`、`/register` | `Login.vue`、`Register.vue` | 登录 / 注册（图形验证码，点击图片刷新，失败自动换题） |
| `/chat/:sessionId?` | — | 旧链接兼容：重定向到工作台（`?session=`） |

> 路由守卫：`requiresAuth` 未登录跳转 `/login?redirect=...`；已登录访问登录/注册页跳 `/`。
> `views/Workbench.vue` 为旧任务工作台视图，当前未挂路由。

## 状态管理（Pinia Stores）

- `stores/auth.js` — 用户认证（token、用户信息、登录/注册/登出）
- `stores/chat.js` — 法律咨询聊天状态（会话列表、消息、流式输出、`pendingInterrupt`、`resumeInterrupt()` 等）

## 目录结构

```
src/
├── api/
│   ├── client.js        # Axios 实例（baseURL、token 注入、401 跳转 /login）
│   ├── chat.js          # 会话列表/消息/删除、SSE 发送/恢复/续跑、pending 探测
│   ├── employees.js     # 员工列表/详情/新建/更新/删除（getDigitalEmployees 过滤 custom）
│   ├── memory.js        # 员工记忆/租户记忆/短期记忆 + 法律「我的背景」
│   ├── graphclaw.js     # 技能连接器 + 自动化 CRUD + 执行历史 GET
│   ├── cases.js         # 案例检索/详情
│   └── documents.js     # 文书模板/流式生成
├── components/
│   ├── AppIcon.vue / ThemeToggle.vue       # 图标封装 / 深浅色切换
│   ├── ConfirmDialog.vue                   # 确认弹窗
│   ├── EmployeeCreateModal.vue             # 新建员工（名称/职责/头像/技能）
│   ├── TaskComposer.vue / UserBackgroundPanel.vue
│   └── chat/
│       ├── ChatInput.vue      # 输入框（圆角卡片、聚焦环、发送按钮）
│       ├── ChatMessage.vue    # 消息气泡（Markdown、阶段时间线、token 用量）
│       ├── ChatSidebar.vue    # 法律聊天侧边栏
│       └── InterruptCard.vue  # HITL 交互卡片（快捷选项 + 文本输入）
├── constants/
│   ├── avatars.js       # 头像预设（/public/avatars）
│   └── taskOptions.js   # 模型/MCP 选项
├── views/               # 见上方路由表
├── stores/              # auth / chat
├── router/index.js
├── style.css            # 设计 token：明/暗主题变量 + legal-theme
├── App.vue
└── main.js              # 挂载前初始化 data-theme 防暗色首帧闪白
```

## 关键交互流程

### 工作台（数字员工）

```
进入工作台 → GET /employees（过滤 custom=false）→ 左栏员工列表（置顶优先，其余保持后端顺序）
点员工 → GET /chat/sessions?employee_id= → 会话按 置顶/今天/昨天/近 7 天/更早 分组（可搜索、重命名、置顶、删除）
点当前员工 / 「新对话」→ 新会话空态（头像 + 员工名 + 快捷问题卡片，未配置则不展示卡片）
发送消息 → SSE POST /chat/stream（带 session_id, employee_id）→ session_id/stage/content → [DONE]
```

- 员工 `⋯` 菜单：员工详情（跳 `/employees/:id`）、置顶、删除（二次确认，后端级联删会话/消息并写审计）。
- 顶部栏显示当前员工头像/名称与当前会话标题或员工职责；流式期间禁用新对话按钮。
- 会话 hover 操作：置顶 / 重命名（行内输入，清空恢复自动标题）/ 删除；AI 回答末尾「复制」按钮。
- 输入框随内容自动增高；窄屏（≤768px）左栏收成抽屉，顶栏菜单按钮展开。

### 员工详情

- 基础信息（名称/职责/头像）+ 系统提示词（提示词模板、字符计数、清空）+ 快捷问题（最多 6 条）。
- 修改后出现保存条（dirty state），`PATCH /employees/{id}` 提交；空提示词保存表示使用默认通用人设。
- 「复制一份」生成副本并跳转新员工详情；「去对话测试」有未保存修改时先保存再返回工作台。

### GraphClaw

- 技能连接器：Skill / MCP / Tool / Plugin 列表与新增/编辑/删除/启停（`/graphclaw/skills`），删除走二次确认。
- 自动化：状态筛选 tab（全部/运行中/已暂停/上次失败，带计数）+ 搜索 + 双列卡片网格（启停开关、结果状态配色）+ 新建/编辑表单（预设周期 + 自定义周期，校验后提交 `/graphclaw/tasks`）。
- 每条自动化卡片底部「历史」按钮懒加载 `/graphclaw/tasks/{id}/history`，展开历史面板展示记录条数与每次运行的状态（成功/失败）、来源、执行时间、耗时与结果摘要；无记录显示「暂无执行记录」。

### 记忆中心

- 三层 tab：员工记忆（按数字员工分组，手动增删改）、短期记忆（只读最近消息）、租户记忆（账号级增删改）。
- 员工记忆 / 租户记忆均支持关键词搜索、标签筛选与行内编辑（`PATCH /memory/...`）；展示条数上限进度。
- 法律员工记忆在 `/legal/memory` 单独维护。

### 法律助手（LangGraph）

```
用户发消息 → POST /chat/stream（employee_id=legal）→ 图执行 → 收到 {interrupt} 事件
→ InterruptCard 替换输入区 → 用户回答 → POST /chat/resume → 图恢复执行 → 正常输出
```

- 崩溃/断线恢复：加载会话或发送异常时探测 `/chat/sessions/{id}/pending`，展示「继续生成」入口（`POST /chat/continue`）。
- 质量门控重试时收到 `{revision: true}`，清空当前草稿气泡重新输出。

### 主题

- `ThemeToggle.vue` 切换 `data-theme`；`localStorage` 手动选择优先，否则跟随系统；暗色变量集中在 `:root[data-theme='dark']`。

## 开发

```bash
# 安装依赖
pnpm install

# 启动开发服务器
pnpm dev

# 构建生产版本
pnpm build

# 预览生产构建
pnpm preview
```

## 后端 API 配置

`src/api/client.js` 中 Axios 的 `baseURL` 为 `/api/v1`（相对路径）。开发环境由 Vite 代理把 `/api` 转发到 `http://localhost:8000`（见 `vite.config.js`）；生产环境由 nginx 反向代理到后端容器（见 `nginx.conf`）。接口列表见根目录 README 的 API 概览。
