<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  listSkills, updateSkill,
  listTasks, createTask, updateTask, deleteTask,
} from '../api/graphclaw'

// ═══════════════════════════════════════════════════════════════
// GraphClaw — 通用编排 Agent，工作台内嵌双视图（侧栏 ?tab= 驱动）：
//   ?tab=tasks  → 定时任务（默认，直接访问 /graphclaw 也是它）
//   ?tab=skills → 技能连接器（内含 Skills / MCP / 插件 三个 tab）
// 阶段 1：数据已接真库（GET/POST/PATCH/DELETE /api/v1/graphclaw/*）
// ═══════════════════════════════════════════════════════════════

const route = useRoute()

const view = computed(() => (route.query.tab === 'skills' ? 'skills' : 'tasks'))

// 加载态 / 错误提示（接口失败不静默，给出可重试入口）
const loading = ref(false)
const error = ref('')

// ── 定时任务（GET/POST/PATCH/DELETE /api/v1/graphclaw/tasks）──
// CronTask: { id, name, schedule(展示文案，后端存 cron 表达式),
//             instruction(到点执行的指令), enabled, next_run,
//             last_result: 'success'|'failed'|'pending' }
const tasks = ref([])

const showTaskForm = ref(false)
const taskForm = ref({ name: '', schedule: '每天 09:00', instruction: '' })
const scheduleOptions = ['每天 09:00', '每周一 08:30', '每小时', '每月 1 日']

async function addTask() {
  if (!taskForm.value.name || !taskForm.value.instruction) return
  try {
    const created = await createTask({
      name: taskForm.value.name,
      schedule: taskForm.value.schedule,
      instruction: taskForm.value.instruction,
      enabled: true,
    })
    tasks.value.unshift(created)
    taskForm.value = { name: '', schedule: scheduleOptions[0], instruction: '' }
    showTaskForm.value = false
  } catch (e) {
    error.value = e.app_message || '创建任务失败，请重试'
  }
}

async function toggleTask(t) {
  const next = !t.enabled
  try {
    const updated = await updateTask(t.id, { enabled: next })
    Object.assign(t, updated)
  } catch (e) {
    error.value = e.app_message || '切换任务状态失败，请重试'
  }
}

async function removeTask(t) {
  try {
    await deleteTask(t.id)
    tasks.value = tasks.value.filter(x => x.id !== t.id)
  } catch (e) {
    error.value = e.app_message || '删除任务失败，请重试'
  }
}

const resultLabel = { success: '上次成功', failed: '上次失败', pending: '待执行' }

const tasksOn = computed(() => tasks.value.filter(t => t.enabled).length)

// ── 技能连接器（GET/POST/PATCH/DELETE /api/v1/graphclaw/skills）──
// Connector: { id, name, type: 'MCP'|'Skill'|'Tool'|'Plugin', scope: 'local'|'remote'(MCP/Tool), desc, enabled }
const connectors = ref([])

// 技能连接器内部三 tab：Skills / MCP / 插件
const skillTab = ref('skills')
const tabDefs = [
  { key: 'skills', label: 'Skills' },
  { key: 'mcp', label: 'MCP' },
  { key: 'plugins', label: '插件' },
]
const tabFilter = { skills: ['Skill'], mcp: ['MCP', 'Tool'], plugins: ['Plugin'] }

// Trae 市场式搜索：按名称/描述过滤当前 tab
const search = ref('')
function hit(c) {
  const q = search.value.trim().toLowerCase()
  return !q || (c.name + ' ' + c.desc).toLowerCase().includes(q)
}

const shownConnectors = computed(() =>
  connectors.value.filter(c => tabFilter[skillTab.value].includes(c.type) && hit(c))
)

// MCP tab 分本地/远程两组（Tool 归远程连接器）
const mcpGroups = computed(() => {
  const items = shownConnectors.value
  return [
    { key: 'local', label: '本地 MCP', hint: '本机进程直连', items: items.filter(c => c.scope === 'local') },
    { key: 'remote', label: '远程 MCP', hint: 'HTTP / SSE 服务', items: items.filter(c => c.scope === 'remote') },
  ].filter(g => g.items.length)
})

const scopeLabel = { local: '本地', remote: '远程' }

// 技能类型主题色（市场类 UI 通行做法：每类一个品牌色 icon 块）
const TYPE_COLORS = {
  Skill: '#00d0a0',   // 薄荷绿：与品牌色一致
  MCP: '#3b82f6',     // 蓝：连接/服务
  Tool: '#f59e0b',    // 橙：工具/执行
  Plugin: '#8b5cf6',  // 紫：扩展/插件
}
const TYPE_INITIAL = { Skill: 'S', MCP: 'M', Tool: 'T', Plugin: 'P' }

function tint(hex, alpha) {
  const r = parseInt(hex.slice(1, 3), 16)
  const g = parseInt(hex.slice(3, 5), 16)
  const b = parseInt(hex.slice(5, 7), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

const tabMeta = computed(() =>
  tabDefs.map(t => ({
    ...t,
    total: connectors.value.filter(c => tabFilter[t.key].includes(c.type)).length,
    on: connectors.value.filter(c => tabFilter[t.key].includes(c.type) && c.enabled).length,
  }))
)

async function toggleConnector(c) {
  try {
    const updated = await updateSkill(c.id, { enabled: !c.enabled })
    Object.assign(c, updated)
  } catch (e) {
    error.value = e.app_message || '切换连接器状态失败，请重试'
  }
}

async function loadAll() {
  loading.value = true
  error.value = ''
  try {
    const [skillList, taskList] = await Promise.all([listSkills(), listTasks()])
    connectors.value = skillList
    tasks.value = taskList
  } catch (e) {
    error.value = e.app_message || '加载编排 Agent 数据失败，请重试'
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)
</script>

<template>
  <div>
    <!-- ==================== 定时任务视图 ==================== -->
    <template v-if="view === 'tasks'">
      <section class="max-w-4xl mx-auto px-4 pt-12 pb-6">
        <div
          class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium tracking-wider uppercase mb-4"
          :style="{ backgroundColor: 'var(--accent-soft)', color: 'var(--nav-active)', border: '1px solid var(--accent-ring)' }"
        >
          <span class="w-1.5 h-1.5 rounded-full" :style="{ backgroundColor: 'var(--accent)' }"></span>
          编排 Agent · 定时任务
        </div>
        <div class="flex items-end justify-between flex-wrap gap-3">
          <div>
            <h1 class="font-serif text-3xl font-bold m-0" :style="{ color: 'var(--text)' }">到点自动执行</h1>
            <p class="text-sm mt-2 mb-0" :style="{ color: 'var(--text-secondary)' }">
              把重复工作交给时间——检索、汇总、推送都可以排期，结果回传邮件 / 工作台。
            </p>
          </div>
          <div class="text-sm pb-1" :style="{ color: 'var(--text-secondary)' }">
            <b class="text-lg" :style="{ color: 'var(--nav-active)' }">{{ tasksOn }}</b>
            <span class="ml-1">/ {{ tasks.length }} 项运行中</span>
          </div>
        </div>
      </section>

      <section class="max-w-4xl mx-auto px-4 pb-14">
        <p v-if="loading" class="text-sm mb-3" :style="{ color: 'var(--text-muted)' }">加载中…</p>
        <p v-else-if="error" class="text-sm mb-3" :style="{ color: '#dc2626' }">
          {{ error }}
          <button @click="loadAll" class="ml-2 underline cursor-pointer bg-transparent border-0 text-sm" :style="{ color: 'var(--nav-active)' }">重试</button>
        </p>
        <div class="rounded-2xl border" :style="{ backgroundColor: 'var(--bg)', borderColor: 'var(--border)' }">
          <div class="flex items-center justify-between px-5 py-4 border-b" :style="{ borderColor: 'var(--border)' }">
            <div>
              <h2 class="font-serif text-base font-bold m-0" :style="{ color: 'var(--text)' }">任务列表</h2>
              <p class="text-xs m-0 mt-0.5" :style="{ color: 'var(--text-muted)' }">到点自动执行，结果可回传邮件/工作台</p>
            </div>
            <button
              @click="showTaskForm = !showTaskForm"
              class="text-sm px-3 py-1.5 rounded-lg text-white cursor-pointer no-underline"
              :style="{ background: 'linear-gradient(135deg, var(--primary), var(--primary-light))' }"
            >{{ showTaskForm ? '收起' : '+ 新建任务' }}</button>
          </div>

          <!-- 新建任务内联表单（mock 提交） -->
          <div v-if="showTaskForm" class="px-5 py-4 border-b space-y-2.5" :style="{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-secondary)' }">
            <input
              v-model="taskForm.name"
              placeholder="任务名称（如：每日法规快报）"
              class="w-full px-3 py-2 rounded-lg border text-sm outline-none"
              :style="{ backgroundColor: 'var(--bg)', borderColor: 'var(--border)', color: 'var(--text)' }"
            />
            <div class="flex flex-wrap gap-1.5">
              <button
                v-for="opt in scheduleOptions"
                :key="opt"
                @click="taskForm.schedule = opt"
                class="text-xs px-2.5 py-1 rounded-full border cursor-pointer"
                :style="taskForm.schedule === opt
                  ? { borderColor: 'var(--primary)', color: 'var(--nav-active)', backgroundColor: 'var(--accent-soft)' }
                  : { borderColor: 'var(--border)', color: 'var(--text-muted)' }"
              >{{ opt }}</button>
            </div>
            <textarea
              v-model="taskForm.instruction"
              rows="2"
              placeholder="到点执行的指令（如：检索最新法规并生成摘要）"
              class="w-full px-3 py-2 rounded-lg border text-sm outline-none resize-none"
              :style="{ backgroundColor: 'var(--bg)', borderColor: 'var(--border)', color: 'var(--text)' }"
            ></textarea>
            <button
              @click="addTask"
              class="w-full py-2 rounded-lg text-sm font-semibold text-white cursor-pointer"
              :style="{ background: 'linear-gradient(135deg, var(--primary), var(--primary-light))' }"
            >创建任务</button>
          </div>

          <ul class="m-0 p-0 list-none">
            <li
              v-for="t in tasks"
              :key="t.id"
              class="px-5 py-3.5 border-b last:border-b-0 flex items-center gap-3"
              :style="{ borderColor: 'var(--border)' }"
            >
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="text-sm font-medium" :style="{ color: t.enabled ? 'var(--text)' : 'var(--text-muted)' }">{{ t.name }}</span>
                  <span
                    class="text-xs px-2 py-0.5 rounded-md"
                    :style="{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)' }"
                  >{{ t.schedule }}</span>
                  <span
                    class="text-xs px-2 py-0.5 rounded-md"
                    :style="t.last_result === 'success'
                      ? { backgroundColor: 'rgba(47, 133, 90, 0.12)', color: '#2f855a' }
                      : t.last_result === 'failed'
                        ? { backgroundColor: 'rgba(220, 38, 38, 0.1)', color: '#dc2626' }
                        : { backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-muted)' }"
                  >{{ resultLabel[t.last_result] }}</span>
                </div>
                <p class="text-xs m-0 mt-1 truncate" :style="{ color: 'var(--text-muted)' }">
                  {{ t.instruction }} · 下次：{{ t.next_run }}
                </p>
              </div>
              <!-- 启停开关 -->
              <button
                @click="toggleTask(t)"
                class="w-9 h-5 rounded-full relative shrink-0 cursor-pointer border-0 transition-colors"
                :style="{ backgroundColor: t.enabled ? 'var(--primary-light)' : 'var(--bg-tertiary)' }"
                :title="t.enabled ? '暂停任务' : '启用任务'"
              >
                <span
                  class="absolute top-0.5 w-3.5 h-3.5 rounded-full bg-white transition-all"
                  :style="{ left: t.enabled ? '18px' : '3px', boxShadow: '0 1px 2px rgba(0,0,0,0.25)' }"
                ></span>
              </button>
              <button
                @click="removeTask(t)"
                class="text-xs px-1.5 cursor-pointer shrink-0 border-0 bg-transparent"
                :style="{ color: 'var(--text-muted)' }"
                title="删除任务"
              >✕</button>
            </li>
          </ul>
        </div>
      </section>
    </template>

    <!-- ==================== 技能连接器视图（三 tab） ==================== -->
    <template v-else>
      <section class="max-w-4xl mx-auto px-4 pt-12 pb-6">
        <div
          class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium tracking-wider uppercase mb-4"
          :style="{ backgroundColor: 'var(--accent-soft)', color: 'var(--nav-active)', border: '1px solid var(--accent-ring)' }"
        >
          <span class="w-1.5 h-1.5 rounded-full" :style="{ backgroundColor: 'var(--accent)' }"></span>
          编排 Agent · 技能连接器 <span class="normal-case">BETA</span>
        </div>
        <h1 class="font-serif text-3xl font-bold m-0" :style="{ color: 'var(--text)' }">给 Agent 装上能力</h1>
        <p class="text-sm mt-2 mb-0" :style="{ color: 'var(--text-secondary)' }">
          Skills、MCP 连接器与插件装上即用，主页对话与定时任务都可挂载。
        </p>

        <!-- 三 tab（Trae 市场式）+ 右侧搜索框 -->
        <div class="flex items-end justify-between mt-6 border-b" :style="{ borderColor: 'var(--border)' }">
          <div class="flex items-center gap-1">
            <button
              v-for="t in tabMeta"
              :key="t.key"
              @click="skillTab = t.key"
              class="px-4 py-2.5 text-sm cursor-pointer bg-transparent border-0 border-b-2 -mb-px transition-colors"
              :style="skillTab === t.key
                ? { color: 'var(--nav-active)', borderColor: 'var(--primary)', fontWeight: 600 }
                : { color: 'var(--text-muted)', borderColor: 'transparent' }"
            >
              {{ t.label }}
              <span
                class="inline-block ml-1.5 px-1.5 rounded-full text-xs align-middle"
                :style="skillTab === t.key
                  ? { backgroundColor: 'var(--accent-soft-strong)', color: 'var(--nav-active)' }
                  : { backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-muted)' }"
              >{{ t.on }}/{{ t.total }}</span>
            </button>
          </div>
          <input
            v-model="search"
            placeholder="搜索名称或描述…"
            class="w-44 px-3 py-1.5 rounded-lg border text-xs outline-none mb-1.5"
            :style="{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border)', color: 'var(--text)' }"
          />
        </div>
      </section>

      <section class="max-w-4xl mx-auto px-4 pb-14">
        <p v-if="loading" class="text-sm mb-3" :style="{ color: 'var(--text-muted)' }">加载中…</p>
        <p v-else-if="error" class="text-sm mb-3" :style="{ color: '#dc2626' }">
          {{ error }}
          <button @click="loadAll" class="ml-2 underline cursor-pointer bg-transparent border-0 text-sm" :style="{ color: 'var(--nav-active)' }">重试</button>
        </p>
        <!-- 搜索无结果 -->
        <p v-if="!loading && !error && !shownConnectors.length" class="py-10 text-center text-sm m-0" :style="{ color: 'var(--text-muted)' }">
          没有匹配「{{ search }}」的连接器
        </p>

        <!-- MCP tab 分本地/远程两组；其他 tab 单组渲染 -->
        <template v-for="g in (skillTab === 'mcp' ? mcpGroups : [{ key: 'all', label: '', items: shownConnectors }])" :key="g.key">
          <div v-if="g.label" class="flex items-baseline gap-2 mt-6 first:mt-0">
            <h3 class="text-sm font-semibold m-0" :style="{ color: 'var(--text)' }">{{ g.label }}</h3>
            <span class="text-xs" :style="{ color: 'var(--text-muted)' }">{{ g.hint }} · {{ g.items.length }} 个</span>
          </div>

          <!-- 卡片网格（Trae 市场卡片风） -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" :class="g.label ? 'mt-3' : 'mt-4'">
            <div
              v-for="c in g.items"
              :key="c.id"
              class="rounded-xl px-4 py-3.5 transition-all sk-card"
              :style="{
                backgroundColor: 'var(--bg)',
                border: c.enabled ? `1px solid ${tint(TYPE_COLORS[c.type], 0.45)}` : '1px solid var(--border)',
                boxShadow: c.enabled ? `0 2px 10px ${tint(TYPE_COLORS[c.type], 0.10)}` : 'none',
              }"
            >
              <div class="flex gap-3">
                <!-- 类型色 icon 块 -->
                <span
                  class="w-9 h-9 rounded-lg flex items-center justify-center text-sm font-bold shrink-0"
                  :style="{
                    backgroundColor: tint(TYPE_COLORS[c.type], 0.12),
                    color: TYPE_COLORS[c.type],
                  }"
                >{{ TYPE_INITIAL[c.type] }}</span>
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="text-sm font-semibold" :style="{ color: 'var(--text)' }">{{ c.name }}</span>
                    <span
                      class="text-xs px-2 py-0.5 rounded-md font-medium"
                      :style="{ backgroundColor: tint(TYPE_COLORS[c.type], 0.10), color: TYPE_COLORS[c.type] }"
                    >{{ c.type }}</span>
                    <span
                      v-if="c.scope"
                      class="text-xs px-1.5 py-0.5 rounded"
                      :style="{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-muted)' }"
                    >{{ scopeLabel[c.scope] }}</span>
                  </div>
                  <p class="text-xs leading-relaxed m-0 mt-1.5" :style="{ color: 'var(--text-muted)' }">{{ c.desc }}</p>
                  <div class="flex items-center justify-between mt-2.5">
                    <span
                      class="text-xs flex items-center gap-1.5"
                      :style="{ color: c.enabled ? TYPE_COLORS[c.type] : 'var(--text-muted)' }"
                    >
                      <span
                        class="w-1.5 h-1.5 rounded-full"
                        :style="{ backgroundColor: c.enabled ? TYPE_COLORS[c.type] : 'var(--text-muted)', opacity: c.enabled ? 1 : 0.4 }"
                      ></span>
                      {{ c.enabled ? '已启用' : '未启用' }}
                    </span>
                    <button
                      @click="toggleConnector(c)"
                      class="w-9 h-5 rounded-full relative shrink-0 cursor-pointer border-0 transition-colors"
                      :style="{ backgroundColor: c.enabled ? 'var(--accent)' : 'var(--bg-tertiary)' }"
                      :title="c.enabled ? '停用' : '启用'"
                    >
                      <span
                        class="absolute top-0.5 w-3.5 h-3.5 rounded-full bg-white transition-all"
                        :style="{ left: c.enabled ? '18px' : '3px', boxShadow: '0 1px 2px rgba(0,0,0,0.25)' }"
                      ></span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </template>

        <div class="rounded-xl px-5 py-4 mt-7" :style="{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)' }">
          <p class="text-xs m-0" :style="{ color: 'var(--text-muted)' }">
            装上即用 · 主页对话与定时任务均可挂载 · 已接入 /api/v1/graphclaw/skills（阶段 1）
          </p>
        </div>
      </section>
    </template>
  </div>
</template>
