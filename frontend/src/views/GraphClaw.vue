<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  listSkills, createSkill, updateSkill, deleteSkill,
  listTasks, createTask, updateTask, deleteTask, listTaskHistory,
} from '../api/graphclaw'
import AppIcon from '../components/AppIcon.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'

// ═══════════════════════════════════════════════════════════════
// GraphClaw — 通用编排 Agent，工作台内嵌双视图（侧栏 ?tab= 驱动）：
//   ?tab=tasks  → 自动化（默认，直接访问 /graphclaw 也是它）
//   ?tab=skills → 技能连接器（内含 Skills / MCP / 插件 三个 tab）
// 阶段 1：数据已接真库（GET/POST/PATCH/DELETE /api/v1/graphclaw/* + 执行历史接口）
// ═══════════════════════════════════════════════════════════════

const route = useRoute()

const view = computed(() => (route.query.tab === 'skills' ? 'skills' : 'tasks'))

// 加载态 / 错误提示（接口失败不静默，给出可重试入口）
const loading = ref(false)
const error = ref('')

// 操作结果提示（保存成功 / 切换失败等），不影响列表渲染，3 秒自动消失
const notice = ref('')
const noticeKind = ref('ok')
let noticeTimer = null
function flash(text, kind = 'ok') {
  notice.value = text
  noticeKind.value = kind
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = '' }, 3200)
}

// ── 自动化（GET/POST/PATCH/DELETE /api/v1/graphclaw/tasks + /tasks/{id}/history）──
// Automation: { id, name, schedule(展示文案), instruction(到点执行的指令), enabled, next_run,
//               last_result: 'success'|'failed'|'pending' }
const tasks = ref([])

const showTaskForm = ref(false)
const editingTaskId = ref(null)
const taskForm = ref({ name: '', schedule: '每天 09:00', instruction: '' })
const scheduleOptions = ['每天 09:00', '工作日 09:00', '每周一 08:30', '每小时', '每月 1 日']
// 自定义周期（不在预设里的周期文案，如「每周五 17:00」）
const customSchedule = ref(false)
const customScheduleText = ref('')

const effectiveSchedule = computed(() =>
  customSchedule.value ? customScheduleText.value.trim() : taskForm.value.schedule
)

const taskFormValid = computed(() =>
  !!(taskForm.value.name.trim() && taskForm.value.instruction.trim() && effectiveSchedule.value)
)

function resetTaskForm() {
  editingTaskId.value = null
  taskForm.value = { name: '', schedule: scheduleOptions[0], instruction: '' }
  customSchedule.value = false
  customScheduleText.value = ''
}

function openTaskForm(task = null) {
  resetTaskForm()
  if (task) {
    editingTaskId.value = task.id
    const preset = scheduleOptions.includes(task.schedule)
    taskForm.value = {
      name: task.name || '',
      schedule: preset ? task.schedule : scheduleOptions[0],
      instruction: task.instruction || '',
    }
    if (!preset) {
      customSchedule.value = true
      customScheduleText.value = task.schedule || ''
    }
  }
  showTaskForm.value = true
}

function toggleTaskForm() {
  if (showTaskForm.value) {
    showTaskForm.value = false
    resetTaskForm()
    return
  }
  openTaskForm()
}

function pickSchedule(opt) {
  taskForm.value.schedule = opt
  customSchedule.value = false
}

function pickCustomSchedule() {
  customSchedule.value = true
  taskForm.value.schedule = ''
}

function closeTaskForm() {
  showTaskForm.value = false
  resetTaskForm()
}

// 任务多了以后按状态筛选 + 关键词搜索，避免列表无限拉长
const taskFilter = ref('all')
const taskKeyword = ref('')
const TASK_FILTERS = [
  { key: 'all', label: '全部' },
  { key: 'on', label: '运行中' },
  { key: 'off', label: '已暂停' },
  { key: 'failed', label: '上次失败' },
]
const taskFilters = computed(() =>
  TASK_FILTERS.map((f) => ({
    ...f,
    count:
      f.key === 'all'
        ? tasks.value.length
        : f.key === 'on'
          ? tasks.value.filter((t) => t.enabled).length
          : f.key === 'off'
            ? tasks.value.filter((t) => !t.enabled).length
            : tasks.value.filter((t) => t.last_result === 'failed').length,
  }))
)
const shownTasks = computed(() => {
  const q = taskKeyword.value.trim().toLowerCase()
  return tasks.value.filter((t) => {
    if (taskFilter.value === 'on' && !t.enabled) return false
    if (taskFilter.value === 'off' && t.enabled) return false
    if (taskFilter.value === 'failed' && t.last_result !== 'failed') return false
    if (!q) return true
    return `${t.name || ''} ${t.instruction || ''}`.toLowerCase().includes(q)
  })
})

function resetTaskFilter() {
  taskFilter.value = 'all'
  taskKeyword.value = ''
}

async function saveTask() {
  const name = taskForm.value.name.trim()
  const instruction = taskForm.value.instruction.trim()
  const schedule = effectiveSchedule.value
  if (!name || !instruction || !schedule) return
  if (customSchedule.value && schedule.length > 64) {
    flash('执行周期不能超过 64 个字符', 'err')
    return
  }
  try {
    if (editingTaskId.value) {
      const updated = await updateTask(editingTaskId.value, { name, schedule, instruction })
      tasks.value = tasks.value.map((x) => (x.id === updated.id ? { ...x, ...updated } : x))
      flash('已保存修改')
    } else {
      const created = await createTask({ name, schedule, instruction, enabled: true })
      tasks.value.unshift(created)
      flash('已创建自动化')
    }
    closeTaskForm()
    resetTaskFilter()
  } catch (e) {
    flash(e.app_message || '保存自动化失败，请重试', 'err')
  }
}

function editTask(t) {
  openTaskForm(t)
}

function toggleTask(t) {
  updateTask(t.id, { enabled: !t.enabled })
    .then((updated) => {
      Object.assign(t, updated)
      flash(updated.enabled ? '已启用' : '已暂停')
    })
    .catch((e) => flash(e.app_message || '切换任务状态失败，请重试', 'err'))
}

// 删除自动化：走统一二次确认弹窗
const pendingDeleteTask = ref(null)

function askRemoveTask(t) {
  pendingDeleteTask.value = t
}

async function confirmRemoveTask() {
  const t = pendingDeleteTask.value
  pendingDeleteTask.value = null
  if (!t) return
  try {
    await deleteTask(t.id)
    tasks.value = tasks.value.filter(x => x.id !== t.id)
    const nextOpen = { ...historyOpen.value }
    const nextHist = { ...historyByTask.value }
    delete nextOpen[t.id]
    delete nextHist[t.id]
    historyOpen.value = nextOpen
    historyByTask.value = nextHist
    flash('已删除自动化')
  } catch (e) {
    flash(e.app_message || '删除自动化失败，请重试', 'err')
  }
}

// ── 执行历史（懒加载：展开某条自动化时请求 /tasks/{id}/history 并缓存）──
const historyOpen = ref({})
const historyByTask = ref({})

async function toggleHistory(t) {
  const open = !historyOpen.value[t.id]
  historyOpen.value = { ...historyOpen.value, [t.id]: open }
  if (open && !historyByTask.value[t.id]?.items) {
    await loadHistory(t.id)
  }
}

async function loadHistory(taskId) {
  historyByTask.value = {
    ...historyByTask.value,
    [taskId]: { loading: true, error: '', items: [] },
  }
  try {
    const items = await listTaskHistory(taskId)
    historyByTask.value = {
      ...historyByTask.value,
      [taskId]: { loading: false, error: '', items },
    }
  } catch (e) {
    historyByTask.value = {
      ...historyByTask.value,
      [taskId]: { loading: false, error: e.app_message || '加载执行历史失败', items: [] },
    }
  }
}

function formatHistoryTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16).replace('T', ' ')
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

function formatDuration(ms) {
  if (!ms) return ''
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`
}

const resultLabel = { success: '上次成功', failed: '上次失败', pending: '待执行' }
const sourceLabel = { schedule: '定时', manual: '手动' }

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
  Skill: '#4353e8',   // 靛蓝：与品牌主色一致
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
    flash(updated.enabled ? `已启用「${updated.name}」` : `已停用「${updated.name}」`)
  } catch (e) {
    flash(e.app_message || '切换连接器状态失败，请重试', 'err')
  }
}

// ── 技能连接器增删改（后端已提供 POST/PATCH/DELETE，这里补齐管理 UI）──
const showSkillForm = ref(false)
const editingSkillId = ref(null)
const skillForm = ref({ name: '', type: 'Skill', scope: 'local', desc: '', enabled: true })
const skillTypeOptions = [
  { value: 'Skill', label: 'Skill' },
  { value: 'MCP', label: 'MCP' },
  { value: 'Tool', label: 'Tool' },
  { value: 'Plugin', label: 'Plugin' },
]
const skillScopeOptions = [
  { value: 'local', label: '本地' },
  { value: 'remote', label: '远程' },
]
const needsScope = computed(() => ['MCP', 'Tool'].includes(skillForm.value.type))
const skillFormValid = computed(() => skillForm.value.name.trim().length > 0)

function resetSkillForm() {
  editingSkillId.value = null
  skillForm.value = { name: '', type: 'Skill', scope: 'local', desc: '', enabled: true }
}

function openSkillForm(c = null) {
  resetSkillForm()
  if (c) {
    editingSkillId.value = c.id
    skillForm.value = {
      name: c.name || '',
      type: c.type || 'Skill',
      scope: c.scope || 'local',
      desc: c.desc || '',
      enabled: !!c.enabled,
    }
  } else {
    // 新建默认落到当前 tab 对应的类型
    const defaultType = { skills: 'Skill', mcp: 'MCP', plugins: 'Plugin' }[skillTab.value] || 'Skill'
    skillForm.value.type = defaultType
  }
  showSkillForm.value = true
}

function closeSkillForm() {
  showSkillForm.value = false
  resetSkillForm()
}

async function saveSkill() {
  const name = skillForm.value.name.trim()
  if (!name) return
  const payload = {
    name,
    type: skillForm.value.type,
    scope: needsScope.value ? skillForm.value.scope : null,
    desc: skillForm.value.desc.trim(),
    enabled: !!skillForm.value.enabled,
  }
  try {
    if (editingSkillId.value) {
      const updated = await updateSkill(editingSkillId.value, payload)
      connectors.value = connectors.value.map((c) => (c.id === updated.id ? updated : c))
      flash('已保存连接器')
    } else {
      const created = await createSkill(payload)
      connectors.value.push(created)
      flash('已添加连接器')
    }
    closeSkillForm()
  } catch (e) {
    flash(e.app_message || '保存连接器失败，请重试', 'err')
  }
}

const pendingDeleteSkill = ref(null)

function askRemoveSkill(c) {
  pendingDeleteSkill.value = c
}

async function confirmRemoveSkill() {
  const c = pendingDeleteSkill.value
  pendingDeleteSkill.value = null
  if (!c) return
  try {
    await deleteSkill(c.id)
    connectors.value = connectors.value.filter((x) => x.id !== c.id)
    flash('已删除连接器')
  } catch (e) {
    flash(e.app_message || '删除连接器失败，请重试', 'err')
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
    <!-- ==================== 自动化视图 ==================== -->
    <template v-if="view === 'tasks'">
      <div class="gc-page">
        <section class="gc-head">
          <div class="gc-badge">
            <span class="gc-badge-dot"></span>
            编排 Agent · 自动化
          </div>
          <div class="gc-head-row">
            <div>
              <h1 class="gc-title">自动化</h1>
              <p class="gc-sub">把重复工作交给自动化——检索、汇总、推送都可以排期执行，每次运行都有历史记录可追溯。</p>
            </div>
            <button class="gc-primary" type="button" @click="toggleTaskForm">
              <AppIcon :name="showTaskForm ? 'x' : 'plus'" :size="14" />
              <span>{{ showTaskForm ? '收起' : '新建自动化' }}</span>
            </button>
          </div>
        </section>

        <section class="gc-body">
          <p v-if="loading" class="gc-loading">加载中…</p>
          <div v-else-if="error" class="gc-error-banner">
            <span>{{ error }}</span>
            <button type="button" @click="loadAll">重试</button>
          </div>
          <div v-if="notice" class="gc-notice" :class="'gc-notice-' + noticeKind">{{ notice }}</div>

          <!-- 新建 / 编辑自动化表单 -->
          <section v-if="showTaskForm" class="gc-form-card">
            <div class="gc-form-head">
              <div>
                <h2>{{ editingTaskId ? '编辑自动化' : '新建自动化' }}</h2>
                <p>{{ editingTaskId ? '修改后立即生效，已有执行历史不受影响。' : '设置触发周期与到点要执行的指令，创建后立即生效。' }}</p>
              </div>
              <button class="gc-icon-btn" type="button" title="收起" aria-label="收起" @click="closeTaskForm">
                <AppIcon name="x" :size="14" />
              </button>
            </div>
            <div class="gc-form-fields">
              <label class="gc-field">
                <span class="gc-label">自动化名称 <i>*</i></span>
                <input
                  v-model="taskForm.name"
                  maxlength="120"
                  placeholder="如：每日法规快报"
                  autocomplete="off"
                />
              </label>
              <div class="gc-field">
                <span class="gc-label">执行周期</span>
                <div class="gc-sched-opts">
                  <button
                    v-for="opt in scheduleOptions"
                    :key="opt"
                    type="button"
                    class="gc-sched-opt"
                    :class="{ on: !customSchedule && taskForm.schedule === opt }"
                    @click="pickSchedule(opt)"
                  >{{ opt }}</button>
                  <button
                    type="button"
                    class="gc-sched-opt"
                    :class="{ on: customSchedule }"
                    @click="pickCustomSchedule"
                  >自定义…</button>
                </div>
                <input
                  v-if="customSchedule"
                  v-model="customScheduleText"
                  class="gc-sched-input"
                  maxlength="64"
                  placeholder="如：每周五 17:00 / 工作日 18:30"
                  autocomplete="off"
                />
              </div>
              <label class="gc-field gc-field-wide">
                <span class="gc-label">执行指令 <i>*</i></span>
                <textarea
                  v-model="taskForm.instruction"
                  rows="3"
                  maxlength="1000"
                  placeholder="到点执行的指令，如：检索最新法规并生成 3 条要点摘要"
                ></textarea>
              </label>
            </div>
            <div class="gc-form-foot">
              <button type="button" class="gc-ghost" @click="closeTaskForm">取消</button>
              <button type="button" class="gc-primary" :disabled="!taskFormValid" @click="saveTask">
                <AppIcon name="check" :size="14" /><span>{{ editingTaskId ? '保存修改' : '创建自动化' }}</span>
              </button>
            </div>
          </section>

          <!-- 工具栏：状态筛选 + 搜索 -->
          <div v-if="tasks.length" class="gc-toolbar">
            <div class="gc-filters">
              <button
                v-for="f in taskFilters"
                :key="f.key"
                type="button"
                class="gc-filter"
                :class="{ on: taskFilter === f.key }"
                @click="taskFilter = f.key"
              >
                <span>{{ f.label }}</span>
                <span class="gc-filter-n">{{ f.count }}</span>
              </button>
            </div>
            <label class="gc-search">
              <AppIcon name="search" :size="13" />
              <input v-model="taskKeyword" placeholder="搜索自动化名称或指令…" autocomplete="off" />
            </label>
          </div>

          <!-- 空态：一个自动化都没有 -->
          <div v-if="!loading && !error && !tasks.length" class="gc-empty">
            <span class="gc-empty-ico"><AppIcon name="clock" :size="22" /></span>
            <h3>还没有自动化</h3>
            <p>把重复工作交给自动化，到点自动执行并把结果回传给你。</p>
            <button class="gc-primary" type="button" @click="openTaskForm">
              <AppIcon name="plus" :size="14" /><span>新建第一个自动化</span>
            </button>
          </div>

          <!-- 有自动化但筛选无结果 -->
          <div v-else-if="tasks.length && !shownTasks.length" class="gc-empty gc-empty-sm">
            <p>没有符合条件的自动化</p>
            <button class="gc-ghost" type="button" @click="resetTaskFilter">清除筛选</button>
          </div>

          <!-- 任务卡片网格 -->
          <div v-if="shownTasks.length" class="gc-task-grid">
            <article
              v-for="t in shownTasks"
              :key="t.id"
              class="gc-task"
              :class="{ off: !t.enabled }"
            >
              <div class="gc-task-top">
                <span class="gc-task-ico" :class="'res-' + t.last_result">
                  <AppIcon name="clock" :size="17" />
                </span>
                <div class="gc-task-title">
                  <h3 :title="t.name">{{ t.name }}</h3>
                  <span class="gc-task-status" :class="t.enabled ? 'on' : 'off'">
                    <i></i>{{ t.enabled ? '运行中' : '已暂停' }}
                  </span>
                </div>
                <button
                  class="gc-switch"
                  :class="{ on: t.enabled }"
                  type="button"
                  :title="t.enabled ? '暂停任务' : '启用任务'"
                  @click="toggleTask(t)"
                >
                  <span class="gc-switch-knob"></span>
                </button>
              </div>

              <div class="gc-task-meta">
                <span class="gc-sched-pill">
                  <AppIcon name="clock" :size="11" />{{ t.schedule }}
                </span>
                <span class="gc-next">下次 · {{ t.next_run || '—' }}</span>
              </div>

              <p class="gc-task-inst" :title="t.instruction">{{ t.instruction || '未填写执行指令' }}</p>

              <!-- 执行历史（懒加载，展开时缓存） -->
              <div v-if="historyOpen[t.id]" class="gc-history">
                <p v-if="historyByTask[t.id]?.loading" class="gc-history-tip">加载中…</p>
                <p v-else-if="historyByTask[t.id]?.error" class="gc-history-tip err">
                  <span>{{ historyByTask[t.id].error }}</span>
                  <button type="button" @click="loadHistory(t.id)">重试</button>
                </p>
                <p v-else-if="!historyByTask[t.id]?.items?.length" class="gc-history-tip">暂无执行记录</p>
                <template v-else>
                  <p class="gc-history-count">共 {{ historyByTask[t.id].items.length }} 条执行记录</p>
                  <ul class="gc-history-list">
                    <li v-for="run in historyByTask[t.id].items" :key="run.id" class="gc-run">
                      <span class="gc-run-dot" :class="run.status === 'success' ? 'ok' : 'bad'"></span>
                      <div class="gc-run-main">
                        <div class="gc-run-top">
                          <span class="gc-run-status" :class="run.status === 'success' ? 'ok' : 'bad'">
                            <AppIcon :name="run.status === 'success' ? 'check' : 'x'" :size="11" />
                            {{ run.status === 'success' ? '成功' : '失败' }}
                          </span>
                          <span class="gc-run-time">{{ formatHistoryTime(run.executed_at) }}</span>
                          <span v-if="run.duration_ms" class="gc-run-dur">{{ formatDuration(run.duration_ms) }}</span>
                          <span v-if="run.source" class="gc-run-src">{{ sourceLabel[run.source] || run.source }}</span>
                        </div>
                        <p class="gc-run-summary">{{ run.summary || '无执行摘要' }}</p>
                      </div>
                    </li>
                  </ul>
                </template>
              </div>

              <div class="gc-task-foot">
                <span class="gc-result" :class="'res-' + (resultLabel[t.last_result] ? t.last_result : 'pending')">
                  <AppIcon
                    :name="t.last_result === 'success' ? 'check' : t.last_result === 'failed' ? 'x' : 'clock'"
                    :size="12"
                  />
                  {{ resultLabel[t.last_result] || '待执行' }}
                </span>
                <div class="gc-task-actions">
                  <button
                    class="gc-hist-btn"
                    type="button"
                    title="编辑自动化"
                    @click="editTask(t)"
                  >
                    <AppIcon name="edit" :size="12" /><span>编辑</span>
                  </button>
                  <button
                    class="gc-hist-btn"
                    :class="{ on: !!historyOpen[t.id] }"
                    type="button"
                    :title="historyOpen[t.id] ? '收起执行历史' : '查看执行历史'"
                    :aria-expanded="!!historyOpen[t.id]"
                    @click="toggleHistory(t)"
                  >
                    <AppIcon name="history" :size="12" /><span>历史</span>
                  </button>
                  <button class="gc-del" type="button" title="删除自动化" @click="askRemoveTask(t)">
                    <AppIcon name="x" :size="13" /><span>删除</span>
                  </button>
                </div>
              </div>
            </article>
          </div>
        </section>
      </div>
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
          Skills、MCP 连接器与插件装上即用，主页对话与自动化都可挂载。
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
          <div class="flex items-center gap-2 mb-1.5">
            <input
              v-model="search"
              placeholder="搜索名称或描述…"
              class="w-44 px-3 py-1.5 rounded-lg border text-xs outline-none"
              :style="{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border)', color: 'var(--text)' }"
            />
            <button type="button" class="sk-add-btn" @click="openSkillForm()">
              <AppIcon name="plus" :size="12" /><span>添加连接器</span>
            </button>
          </div>
        </div>
      </section>

      <!-- 添加 / 编辑连接器表单 -->
      <section v-if="showSkillForm" class="max-w-4xl mx-auto px-4">
        <div class="sk-form-card">
          <div class="sk-form-head">
            <div>
              <h2>{{ editingSkillId ? '编辑连接器' : '添加连接器' }}</h2>
              <p>连接器目录全局共享：创建、启用或删除都会对所有账号生效。</p>
            </div>
            <button class="gc-icon-btn" type="button" title="收起" aria-label="收起" @click="closeSkillForm">
              <AppIcon name="x" :size="14" />
            </button>
          </div>
          <div class="sk-form-grid">
            <label class="sk-field">
              <span class="sk-label">名称 <i>*</i></span>
              <input v-model="skillForm.name" maxlength="120" placeholder="如：合同模板 MCP" autocomplete="off" />
            </label>
            <div class="sk-field">
              <span class="sk-label">类型</span>
              <div class="sk-choice-row">
                <button
                  v-for="o in skillTypeOptions"
                  :key="o.value"
                  type="button"
                  class="sk-choice"
                  :class="{ on: skillForm.type === o.value }"
                  @click="skillForm.type = o.value"
                >{{ o.label }}</button>
              </div>
            </div>
            <div v-if="needsScope" class="sk-field">
              <span class="sk-label">接入方式</span>
              <div class="sk-choice-row">
                <button
                  v-for="o in skillScopeOptions"
                  :key="o.value"
                  type="button"
                  class="sk-choice"
                  :class="{ on: skillForm.scope === o.value }"
                  @click="skillForm.scope = o.value"
                >{{ o.label }}</button>
              </div>
            </div>
            <div class="sk-field">
              <span class="sk-label">状态</span>
              <div class="sk-choice-row">
                <button
                  type="button"
                  class="sk-choice"
                  :class="{ on: skillForm.enabled }"
                  @click="skillForm.enabled = !skillForm.enabled"
                >{{ skillForm.enabled ? '启用' : '停用' }}</button>
              </div>
            </div>
            <label class="sk-field sk-field-wide">
              <span class="sk-label">描述</span>
              <input v-model="skillForm.desc" placeholder="一句话说明它能做什么" autocomplete="off" />
            </label>
          </div>
          <div class="sk-form-foot">
            <button type="button" class="gc-ghost" @click="closeSkillForm">取消</button>
            <button type="button" class="gc-primary" :disabled="!skillFormValid" @click="saveSkill">
              <AppIcon name="check" :size="14" /><span>{{ editingSkillId ? '保存修改' : '添加连接器' }}</span>
            </button>
          </div>
        </div>
      </section>

      <section class="max-w-4xl mx-auto px-4 pb-14">
        <p v-if="loading" class="text-sm mb-3" :style="{ color: 'var(--text-muted)' }">加载中…</p>
        <p v-else-if="error" class="text-sm mb-3" :style="{ color: '#dc2626' }">
          {{ error }}
          <button @click="loadAll" class="ml-2 underline cursor-pointer bg-transparent border-0 text-sm" :style="{ color: 'var(--nav-active)' }">重试</button>
        </p>
        <div v-if="notice" class="gc-notice" :class="'gc-notice-' + noticeKind">{{ notice }}</div>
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
                  <div class="flex items-center justify-between mt-2.5 gap-2">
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
                    <div class="flex items-center gap-1">
                      <button type="button" class="sk-icon-act" title="编辑连接器" aria-label="编辑连接器" @click="openSkillForm(c)">
                        <AppIcon name="edit" :size="12" />
                      </button>
                      <button type="button" class="sk-icon-act sk-icon-danger" title="删除连接器" aria-label="删除连接器" @click="askRemoveSkill(c)">
                        <AppIcon name="x" :size="12" />
                      </button>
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
          </div>
        </template>

        <div class="rounded-xl px-5 py-4 mt-7" :style="{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)' }">
          <p class="text-xs m-0" :style="{ color: 'var(--text-muted)' }">
            装上即用 · 支持新增 / 编辑 / 停用 / 删除 · 主页对话与自动化均可挂载 · 已接入 /api/v1/graphclaw/skills（阶段 1）
          </p>
        </div>
      </section>
    </template>

    <ConfirmDialog
      :open="!!pendingDeleteTask"
      title="删除自动化"
      :message="pendingDeleteTask ? `确认删除自动化「${pendingDeleteTask.name}」？其执行历史会一并删除，不可恢复。` : ''"
      confirm-text="删除"
      @cancel="pendingDeleteTask = null"
      @confirm="confirmRemoveTask"
    />

    <ConfirmDialog
      :open="!!pendingDeleteSkill"
      title="删除连接器"
      :message="pendingDeleteSkill ? `确认删除连接器「${pendingDeleteSkill.name}」？连接器目录全局共享，删除后所有账号都无法再使用它。` : ''"
      confirm-text="删除"
      @cancel="pendingDeleteSkill = null"
      @confirm="confirmRemoveSkill"
    />
  </div>
</template>

<style scoped>
/* ── 自动化：卡片网格 + 状态筛选 + 执行历史 ── */
.gc-page {
  --gc-ok: #16a34a;
  --gc-ok-bg: rgba(22, 163, 74, 0.10);
  --gc-bad: #dc2626;
  --gc-bad-bg: rgba(220, 38, 38, 0.09);
  --gc-warn: #d97706;
  --gc-warn-bg: rgba(217, 119, 6, 0.12);
  padding: 44px 16px 56px;
}
:global(:root[data-theme='dark']) .gc-page {
  --gc-ok: #4ade80;
  --gc-ok-bg: rgba(74, 222, 128, 0.12);
  --gc-bad: #f87171;
  --gc-bad-bg: rgba(248, 113, 113, 0.12);
  --gc-warn: #fbbf24;
  --gc-warn-bg: rgba(251, 191, 36, 0.14);
}
.gc-head,
.gc-body { max-width: 896px; margin-left: auto; margin-right: auto; }

.gc-badge {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 4px 11px; margin-bottom: 14px;
  border: 1px solid var(--accent-ring); border-radius: 999px;
  background: var(--accent-soft); color: var(--nav-active);
  font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase;
}
.gc-badge-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); }
.gc-head-row {
  display: flex; align-items: flex-end; justify-content: space-between;
  gap: 16px; flex-wrap: wrap;
}
.gc-title {
  margin: 0;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 30px; font-weight: 700; letter-spacing: -.01em;
  color: var(--text);
}
.gc-sub {
  margin: 8px 0 0;
  font-size: 13.5px; line-height: 1.65;
  color: var(--text-secondary);
}

.gc-primary,
.gc-ghost {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  height: 36px; padding: 0 14px;
  border-radius: 10px;
  font-size: 13px; font-weight: 500; font-family: inherit;
  cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s, box-shadow .12s, transform .12s;
}
.gc-primary {
  border: none; color: #fff; font-weight: 600;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  box-shadow: 0 2px 8px var(--accent-ring);
}
.gc-primary:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 4px 14px var(--accent-ring); }
.gc-primary:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; transform: none; }
.gc-ghost { border: 1px solid var(--border-strong); background: var(--bg); color: var(--text-secondary); }
.gc-ghost:hover { color: var(--text); border-color: var(--text-muted); background: var(--bg-secondary); }

.gc-body { margin-top: 22px; }
.gc-loading { margin: 0; font-size: 13px; color: var(--text-muted); }
.gc-error-banner {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 10px 14px; margin-bottom: 14px;
  border: 1px solid rgba(220, 38, 38, 0.25); border-radius: 10px;
  background: var(--gc-bad-bg); color: var(--gc-bad);
  font-size: 12.5px;
}
.gc-error-banner button {
  border: none; background: transparent; color: inherit;
  font-size: 12.5px; font-family: inherit; cursor: pointer; text-decoration: underline;
}

/* 操作反馈条（成功 / 失败），不遮挡列表 */
.gc-notice {
  margin: 0 0 12px;
  padding: 8px 12px;
  border-radius: 9px;
  border: 1px solid transparent;
  font-size: 12.5px;
  line-height: 1.5;
}
.gc-notice-ok {
  color: #15803d;
  background: rgba(22, 163, 74, .10);
  border-color: rgba(22, 163, 74, .25);
}
.gc-notice-err {
  color: #dc2626;
  background: rgba(220, 38, 38, .08);
  border-color: rgba(220, 38, 38, .25);
}

/* ── 新建表单 ── */
.gc-form-card {
  margin-bottom: 16px; padding: 18px 18px 16px;
  border: 1px solid var(--border); border-radius: 14px;
  background: var(--bg); box-shadow: var(--shadow-sm);
}
.gc-form-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.gc-form-head h2 { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.gc-form-head p { margin: 4px 0 0; font-size: 11.5px; color: var(--text-muted); }
.gc-icon-btn {
  width: 28px; height: 28px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg); color: var(--text-muted); cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.gc-icon-btn:hover { color: var(--text); border-color: var(--border-strong); background: var(--bg-secondary); }

.gc-form-fields {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 13px;
}
.gc-field { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
.gc-field-wide { grid-column: 1 / -1; }
.gc-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); }
.gc-label i { font-style: normal; color: var(--gc-bad); margin-left: 1px; }
.gc-field input,
.gc-field textarea {
  width: 100%; box-sizing: border-box;
  padding: 0 11px; height: 36px;
  border: 1px solid var(--border-strong); border-radius: 9px;
  background: var(--bg-secondary); color: var(--text);
  font-size: 12.5px; font-family: inherit; outline: none;
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.gc-field textarea {
  height: auto; min-height: 78px; padding: 9px 11px;
  line-height: 1.6; resize: vertical;
}
.gc-field input::placeholder,
.gc-field textarea::placeholder { color: var(--text-muted); }
.gc-field input:focus,
.gc-field textarea:focus {
  border-color: var(--primary-light); background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.gc-sched-opts { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-height: 36px; }
.gc-sched-opt {
  height: 30px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg-secondary); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.gc-sched-opt:hover { color: var(--text); border-color: var(--border-strong); }
.gc-sched-opt.on {
  color: var(--nav-active); border-color: var(--primary-light);
  background: var(--accent-soft); font-weight: 600;
}
.gc-sched-input {
  width: 100%;
  max-width: 260px;
  height: 32px;
  padding: 0 10px;
  margin-top: 2px;
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  background: var(--bg-secondary);
  color: var(--text);
  font-size: 12px;
  font-family: inherit;
  outline: none;
}
.gc-sched-input:focus {
  border-color: var(--primary-light);
  background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.gc-form-foot { display: flex; align-items: center; justify-content: flex-end; gap: 8px; margin-top: 14px; }

/* ── 工具栏：状态筛选 + 搜索 ── */
.gc-toolbar {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px; flex-wrap: wrap;
  margin-bottom: 14px;
}
.gc-filters {
  display: inline-flex; align-items: center; gap: 2px;
  padding: 3px; border-radius: 11px;
  border: 1px solid var(--border); background: var(--bg-secondary);
}
.gc-filter {
  display: inline-flex; align-items: center; gap: 6px;
  height: 30px; padding: 0 10px;
  border: none; border-radius: 8px;
  background: transparent; color: var(--text-secondary);
  font-size: 12.5px; font-family: inherit; cursor: pointer;
  transition: background-color .12s, color .12s, box-shadow .12s;
}
.gc-filter:hover { color: var(--text); }
.gc-filter.on {
  background: var(--bg); color: var(--nav-active); font-weight: 600;
  box-shadow: var(--shadow-sm);
}
.gc-filter-n {
  min-width: 18px; padding: 0 5px; height: 18px; line-height: 18px;
  border-radius: 999px; text-align: center;
  background: var(--bg-tertiary); color: var(--text-muted);
  font-size: 10.5px; font-weight: 600; font-variant-numeric: tabular-nums;
}
.gc-filter.on .gc-filter-n { background: var(--accent-soft-strong); color: var(--nav-active); }
.gc-search {
  display: flex; align-items: center; gap: 7px;
  height: 34px; padding: 0 11px;
  border: 1px solid var(--border); border-radius: 10px;
  background: var(--bg-secondary); color: var(--text-muted);
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.gc-search:focus-within {
  border-color: var(--primary-light); background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.gc-search input {
  width: 176px; border: none; outline: none; background: transparent;
  color: var(--text); font-size: 12.5px; font-family: inherit;
}
.gc-search input::placeholder { color: var(--text-muted); }

/* ── 任务卡片 ── */
.gc-task-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px;
}
.gc-task {
  display: flex; flex-direction: column;
  padding: 16px 16px 12px;
  border: 1px solid var(--border); border-radius: 14px;
  background: var(--bg); box-shadow: var(--shadow-sm);
  transition: border-color .15s, box-shadow .15s, transform .15s;
}
.gc-task:hover {
  border-color: var(--accent-ring); box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}
.gc-task-top { display: flex; align-items: flex-start; gap: 10px; }
.gc-task-ico {
  width: 38px; height: 38px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 11px;
  background: var(--accent-soft); color: var(--nav-active);
}
.gc-task-ico.res-success { background: var(--gc-ok-bg); color: var(--gc-ok); }
.gc-task-ico.res-failed { background: var(--gc-bad-bg); color: var(--gc-bad); }
.gc-task.off .gc-task-ico { background: var(--bg-tertiary); color: var(--text-muted); }
.gc-task-title { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; padding-top: 1px; }
.gc-task-title h3 {
  margin: 0; padding: 0;
  font-size: 14px; font-weight: 600; line-height: 1.35; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.gc-task.off .gc-task-title h3 { color: var(--text-muted); }
.gc-task-status {
  display: inline-flex; align-items: center; gap: 5px; width: fit-content;
  font-size: 11px; font-weight: 500;
}
.gc-task-status i { width: 6px; height: 6px; border-radius: 50%; }
.gc-task-status.on { color: var(--gc-ok); }
.gc-task-status.on i { background: var(--gc-ok); box-shadow: 0 0 0 3px var(--gc-ok-bg); }
.gc-task-status.off { color: var(--text-muted); }
.gc-task-status.off i { background: var(--text-muted); opacity: .6; }

.gc-switch {
  position: relative; flex-shrink: 0;
  width: 38px; height: 22px; padding: 0; margin-top: 2px;
  border: none; border-radius: 999px;
  background: var(--bg-tertiary); cursor: pointer;
  transition: background-color .18s;
}
.gc-switch.on { background: var(--primary); }
.gc-switch-knob {
  position: absolute; top: 3px; left: 3px;
  width: 16px; height: 16px; border-radius: 50%;
  background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, .25);
  transition: transform .18s;
}
.gc-switch.on .gc-switch-knob { transform: translateX(16px); }

.gc-task-meta {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  margin-top: 11px;
}
.gc-sched-pill {
  display: inline-flex; align-items: center; gap: 4px;
  height: 24px; padding: 0 8px;
  border: 1px solid var(--border); border-radius: 7px;
  background: var(--bg-secondary); color: var(--text-secondary);
  font-size: 11.5px; font-weight: 500; white-space: nowrap;
}
.gc-task.off .gc-sched-pill { background: transparent; color: var(--text-muted); }
.gc-next { font-size: 11.5px; color: var(--text-muted); }

.gc-task-inst {
  flex: 1;
  margin: 10px 0 12px;
  min-height: 42px;
  font-size: 12.5px; line-height: 1.65; color: var(--text-secondary);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden;
}
.gc-task.off .gc-task-inst { color: var(--text-muted); }

.gc-task-foot {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding-top: 9px;
  border-top: 1px solid var(--border);
}
.gc-result {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11.5px; font-weight: 500; color: var(--text-muted);
}
.gc-result.res-success { color: var(--gc-ok); }
.gc-result.res-failed { color: var(--gc-bad); }
.gc-result.res-pending { color: var(--text-muted); }
.gc-del {
  display: inline-flex; align-items: center; gap: 4px;
  height: 28px; padding: 0 8px;
  border: none; border-radius: 7px;
  background: transparent; color: var(--text-muted);
  font-size: 11.5px; font-family: inherit; cursor: pointer;
  transition: color .12s, background-color .12s;
}
.gc-del:hover { color: var(--gc-bad); background: var(--gc-bad-bg); }
.gc-task-actions { display: inline-flex; align-items: center; gap: 2px; }
.gc-hist-btn {
  display: inline-flex; align-items: center; gap: 4px;
  height: 28px; padding: 0 8px;
  border: none; border-radius: 7px;
  background: transparent; color: var(--text-muted);
  font-size: 11.5px; font-family: inherit; cursor: pointer;
  transition: color .12s, background-color .12s;
}
.gc-hist-btn:hover,
.gc-hist-btn.on { color: var(--nav-active); background: var(--accent-soft); }

/* ── 执行历史面板 ── */
.gc-history {
  margin: 0 0 11px;
  padding: 9px 10px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--bg-secondary);
}
.gc-history-tip {
  margin: 0; font-size: 11.5px; color: var(--text-muted);
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
}
.gc-history-tip.err { color: var(--gc-bad); }
.gc-history-tip button {
  border: none; background: transparent; color: inherit;
  font-size: 11.5px; font-family: inherit; cursor: pointer; text-decoration: underline;
}
.gc-history-list {
  list-style: none; margin: 0; padding: 0;
  display: flex; flex-direction: column; gap: 8px;
}
.gc-run { display: flex; align-items: flex-start; gap: 8px; }
.gc-run + .gc-run { padding-top: 8px; border-top: 1px dashed var(--border); }
.gc-run-dot {
  width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0;
  margin-top: 5px; background: var(--text-muted);
}
.gc-run-dot.ok { background: var(--gc-ok); box-shadow: 0 0 0 3px var(--gc-ok-bg); }
.gc-run-dot.bad { background: var(--gc-bad); box-shadow: 0 0 0 3px var(--gc-bad-bg); }
.gc-run-main { flex: 1; min-width: 0; }
.gc-run-top { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.gc-run-status {
  display: inline-flex; align-items: center; gap: 3px;
  font-size: 11px; font-weight: 600;
}
.gc-run-status.ok { color: var(--gc-ok); }
.gc-run-status.bad { color: var(--gc-bad); }
.gc-run-time { font-size: 10.5px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
.gc-run-dur { font-size: 10.5px; color: var(--text-muted); }
.gc-history-count {
  margin: 0 0 7px;
  font-size: 10.5px;
  color: var(--text-muted);
}
.gc-run-src {
  font-size: 10px;
  padding: 0 5px;
  border-radius: 4px;
  color: var(--text-muted);
  background: var(--bg);
  border: 1px solid var(--border);
}
.gc-run-summary {
  margin: 3px 0 0; font-size: 11.5px; line-height: 1.55; color: var(--text-secondary);
  word-break: break-word;
}

/* ── 空态 ── */
.gc-empty {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 8px; text-align: center;
  padding: 46px 20px;
  border: 1px dashed var(--border-strong); border-radius: 16px;
  background: var(--bg-secondary);
}
.gc-empty-ico {
  width: 52px; height: 52px; margin-bottom: 4px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 16px; background: var(--accent-soft); color: var(--nav-active);
}
.gc-empty h3 { margin: 0; font-size: 15px; font-weight: 600; color: var(--text); }
.gc-empty p { margin: 0 0 10px; max-width: 340px; font-size: 12.5px; line-height: 1.6; color: var(--text-muted); }
.gc-empty-sm { padding: 32px 20px; }
.gc-empty-sm p { margin-bottom: 2px; }

/* ── 技能连接器：添加 / 编辑表单与卡片操作 ── */
.sk-add-btn {
  display: inline-flex; align-items: center; gap: 4px;
  height: 30px; padding: 0 10px; flex-shrink: 0;
  border: 1px solid var(--border-strong); border-radius: 8px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.sk-add-btn:hover {
  color: var(--nav-active); border-color: var(--accent-ring); background: var(--accent-soft);
}
.sk-form-card {
  margin-bottom: 16px; padding: 16px 18px;
  border: 1px solid var(--border); border-radius: 14px;
  background: var(--bg); box-shadow: var(--shadow-sm);
}
.sk-form-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 12px; margin-bottom: 13px;
}
.sk-form-head h2 { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.sk-form-head p { margin: 4px 0 0; font-size: 11.5px; color: var(--text-muted); }
.sk-form-grid {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px;
}
.sk-field { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.sk-field-wide { grid-column: 1 / -1; }
.sk-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); }
.sk-label i { font-style: normal; color: #dc2626; margin-left: 1px; }
.sk-field input {
  width: 100%; box-sizing: border-box;
  height: 36px; padding: 0 11px;
  border: 1px solid var(--border-strong); border-radius: 9px;
  background: var(--bg-secondary); color: var(--text);
  font-size: 12.5px; font-family: inherit; outline: none;
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.sk-field input::placeholder { color: var(--text-muted); }
.sk-field input:focus {
  border-color: var(--primary-light); background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.sk-choice-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-height: 36px; }
.sk-choice {
  height: 30px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg-secondary); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.sk-choice:hover { color: var(--text); border-color: var(--border-strong); }
.sk-choice.on {
  color: var(--nav-active); border-color: var(--primary-light);
  background: var(--accent-soft); font-weight: 600;
}
.sk-form-foot { display: flex; align-items: center; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.sk-icon-act {
  display: inline-flex; align-items: center; justify-content: center;
  width: 26px; height: 26px; padding: 0;
  border: none; border-radius: 7px; background: transparent;
  color: var(--text-muted); cursor: pointer;
  transition: color .12s, background-color .12s;
}
.sk-icon-act:hover { color: var(--text); background: var(--bg-tertiary); }
.sk-icon-danger:hover { color: #dc2626; background: rgba(220, 38, 38, .08); }

@media (max-width: 720px) {
  .gc-task-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 640px) {
  .sk-form-grid { grid-template-columns: minmax(0, 1fr); }
  .gc-page { padding: 28px 14px 40px; }
  .gc-title { font-size: 26px; }
  .gc-form-fields { grid-template-columns: minmax(0, 1fr); }
  .gc-search { flex: 1; }
  .gc-search input { width: 100%; }
}
</style>
