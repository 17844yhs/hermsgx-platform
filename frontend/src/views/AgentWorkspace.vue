<script setup>
// 工作台主壳：左栏 = 数字员工（技能装配产物）→ 该数字员工的会话；主区 = 它的真实对话。
// 一个数字员工 = 一套技能组合，一个新对话 = 该数字员工的一个新实例（新的 session）。
// 定制化员工（法律员工）不在这里：它在员工名册，点进去是法律助手界面（/legal）。
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'
import { useChatStore } from '../stores/chat'
import { getDigitalEmployees, deleteEmployee } from '../api/employees'
import { avatarSrc } from '../constants/avatars'
import ChatMessage from '../components/chat/ChatMessage.vue'
import ChatInput from '../components/chat/ChatInput.vue'
import InterruptCard from '../components/chat/InterruptCard.vue'
import EmployeeCreateModal from '../components/EmployeeCreateModal.vue'
import AppIcon from '../components/AppIcon.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import ThemeToggle from '../components/ThemeToggle.vue'

const auth = useAuthStore()
const chat = useChatStore()
const route = useRoute()
const router = useRouter()

// 子视图（员工库 / 自动化 / 技能连接器）渲染在内容区，侧栏常驻
const showChat = computed(() => route.path === '/')

// 窄屏下左栏收成抽屉（点击遮罩 / 选完会话自动关）
const sideOpen = ref(false)

// 删除会话：先弹二次确认，避免手滑清掉历史
const pendingDeleteSession = ref(null)

function askDeleteSession(s) {
  if (chat.isStreaming) return
  pendingDeleteSession.value = s
}

async function confirmDeleteSession() {
  const target = pendingDeleteSession.value
  pendingDeleteSession.value = null
  if (target) await chat.removeSession(target.session_id)
}

// 删除数字员工（内置员工不可删）：删当前员工时自动切到剩下的第一个，没有则回空态
const pendingDeleteEmployee = ref(null)
const deletingEmployee = ref(false)
const deleteEmpError = ref('')

// 员工卡片右上角「更多」菜单（员工详情 / 置顶 / 删除）
const openEmpMenu = ref(null)

function toggleEmpMenu(id) {
  openEmpMenu.value = openEmpMenu.value === id ? null : id
}

function closeEmpMenu() {
  openEmpMenu.value = null
}

function openEmployeeDetail(g) {
  openEmpMenu.value = null
  router.push({ name: 'EmployeeDetail', params: { employeeId: g.id } })
}

function menuPinEmployee(g) {
  togglePin(g.id)
  openEmpMenu.value = null
}

function menuDeleteEmployee(g) {
  openEmpMenu.value = null
  askDeleteEmployee(g)
}

function askDeleteEmployee(g) {
  if (chat.isStreaming) return
  deleteEmpError.value = ''
  pendingDeleteEmployee.value = g
}

function cancelDeleteEmployee() {
  pendingDeleteEmployee.value = null
  deleteEmpError.value = ''
}

async function confirmDeleteEmployee() {
  const target = pendingDeleteEmployee.value
  if (!target || deletingEmployee.value) return
  deletingEmployee.value = true
  deleteEmpError.value = ''
  try {
    await deleteEmployee(target.id)
    employees.value = employees.value.filter((x) => x.id !== target.id)
    pinned.value = pinned.value.filter((id) => id !== target.id)
    recent.value = recent.value.filter((id) => id !== target.id)
    localStorage.setItem('pinned_employees', JSON.stringify(pinned.value))
    localStorage.setItem('recent_employees', JSON.stringify(recent.value))
    pendingDeleteEmployee.value = null
    if (chat.currentEmployeeId === target.id) {
      const next = employees.value[0]
      if (next) {
        await chat.switchEmployee(next.id)
      } else {
        chat.currentEmployeeId = ''
        chat.newSession()
        chat.sessions = []
      }
    }
  } catch (e) {
    deleteEmpError.value = e?.response?.data?.detail || e?.response?.data?.message || '删除失败，请稍后重试'
  } finally {
    deletingEmployee.value = false
  }
}

// ── 员工 ──
// 左栏结构 = 新对话入口 + 员工切换（单行）+ 当前员工的会话（按时间分组）
const employees = ref([])
const loadingEmployees = ref(false)
const showCreate = ref(false)

const currentEmployee = computed(
  () => employees.value.find((e) => e.id === chat.currentEmployeeId) || employees.value[0] || null
)

// 置顶 & 最近使用：前端本地偏好，不值得进后端（换设备重来即可）
const pinned = ref(JSON.parse(localStorage.getItem('pinned_employees') || '[]'))
const recent = ref(JSON.parse(localStorage.getItem('recent_employees') || '[]'))

function remember(id) {
  recent.value = [id, ...recent.value.filter((x) => x !== id)].slice(0, 12)
  localStorage.setItem('recent_employees', JSON.stringify(recent.value))
}

function togglePin(id) {
  pinned.value = pinned.value.includes(id)
    ? pinned.value.filter((x) => x !== id)
    : [...pinned.value, id]
  localStorage.setItem('pinned_employees', JSON.stringify(pinned.value))
}

/** 排序：置顶优先，其余保持后端返回顺序（点击切换时不重排，避免列表跳动） */
const orderedEmployees = computed(() => {
  const rank = (e) => (pinned.value.includes(e.id) ? 0 : 1)
  return [...employees.value].sort((a, b) => rank(a) - rank(b))
})

/**
 * 左栏会话区：只列当前员工的会话，按时间分组（今天 / 昨天 / 近 7 天 / 更早）。
 * 会话不再挂在各自员工下面做二级树：员工只负责「和谁聊」，会话区专注「聊过什么」。
 */
const sessionKeyword = ref('')
const sessionSearchOpen = ref(false)
const sessionSearchEl = ref(null)

const currentSessions = computed(() => {
  const id = chat.currentEmployeeId
  return [...(chat.allSessions || [])]
    .filter((s) => s.employee_id === id)
    .sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))
})

const SESSION_BUCKETS = [
  { key: 'today', label: '今天' },
  { key: 'yesterday', label: '昨天' },
  { key: 'week', label: '近 7 天' },
  { key: 'earlier', label: '更早' },
]

function sessionBucket(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return 'earlier'
  const dayStart = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime()
  const days = Math.floor((dayStart(new Date()) - dayStart(d)) / 86400000)
  if (days <= 0) return 'today'
  if (days === 1) return 'yesterday'
  if (days < 7) return 'week'
  return 'earlier'
}

const sessionGroups = computed(() => {
  const q = sessionKeyword.value.trim().toLowerCase()
  const list = q
    ? currentSessions.value.filter((s) => (s.title || '').toLowerCase().includes(q))
    : currentSessions.value
  const pinnedItems = list.filter((s) => s.pinned)
  const map = { today: [], yesterday: [], week: [], earlier: [] }
  for (const s of list) {
    if (s.pinned) continue
    map[sessionBucket(s.created_at)].push(s)
  }
  const groups = []
  if (pinnedItems.length) groups.push({ key: 'pinned', label: '置顶', items: pinnedItems })
  for (const b of SESSION_BUCKETS) {
    if (map[b.key].length) groups.push({ ...b, items: map[b.key] })
  }
  return groups
})

// ── 会话重命名 / 置顶（对齐 ChatGPT / Claude 的会话管理）──
const renamingSessionId = ref(null)
const renameDraft = ref('')
const sessionError = ref('')
let sessionErrorTimer = null

function flashSessionError(msg) {
  sessionError.value = msg
  if (sessionErrorTimer) clearTimeout(sessionErrorTimer)
  sessionErrorTimer = setTimeout(() => { sessionError.value = '' }, 3200)
}

async function startRename(s) {
  if (chat.isStreaming) return
  renamingSessionId.value = s.session_id
  renameDraft.value = s.custom_title || s.title || ''
  await nextTick()
  const el = document.querySelector('.aw-sess-rename')
  el?.focus()
  el?.select()
}

function cancelRename() {
  renamingSessionId.value = null
  renameDraft.value = ''
}

async function commitRename(s) {
  if (renamingSessionId.value !== s.session_id) return
  const next = renameDraft.value.trim()
  const current = s.custom_title || ''
  renamingSessionId.value = null
  // 没改动，或输入正好等于自动标题 → 不请求后端
  if (next === current || (!current && next === s.title)) return
  try {
    await chat.renameSession(s.session_id, next)
  } catch (e) {
    flashSessionError(e?.app_message || e?.response?.data?.detail || '重命名失败，请重试')
  }
}

async function togglePinSession(s) {
  if (chat.isStreaming) return
  try {
    await chat.setSessionPinned(s.session_id, !s.pinned)
  } catch (e) {
    flashSessionError(e?.app_message || e?.response?.data?.detail || '置顶操作失败，请重试')
  }
}

const currentSessionTitle = computed(() => {
  const s = currentSessions.value.find((x) => x.session_id === chat.currentSessionId)
  return s?.title || ''
})

async function toggleSessionSearch() {
  sessionSearchOpen.value = !sessionSearchOpen.value
  if (!sessionSearchOpen.value) {
    sessionKeyword.value = ''
    return
  }
  await nextTick()
  sessionSearchEl.value?.focus()
}

async function loadEmployees() {
  loadingEmployees.value = true
  try {
    // 只取数字员工：定制化员工（法律员工）走员工名册，不占工作台席位
    employees.value = await getDigitalEmployees()
    // 本地记住的员工可能已被删除：回落到第一个；一个都没有就留空（走空态）
    if (!employees.value.some((e) => e.id === chat.currentEmployeeId)) {
      chat.currentEmployeeId = employees.value[0]?.id || ''
    }
  } catch {
    employees.value = []
  } finally {
    loadingEmployees.value = false
  }
}

async function pickEmployee(emp) {
  if (chat.isStreaming) return
  remember(emp.id)
  sideOpen.value = false
  if (chat.currentEmployeeId === emp.id) {
    // 点当前员工 = 在该员工下新建会话（清空当前对话回到空态）
    chat.newSession()
  } else {
    sessionKeyword.value = ''
    sessionSearchOpen.value = false
    await chat.switchEmployee(emp.id)
  }
  if (!showChat.value) router.push('/')
}

function onEmployeeCreated(emp) {
  employees.value.push(emp)
  showCreate.value = false
  remember(emp.id)
  sessionKeyword.value = ''
  sessionSearchOpen.value = false
  chat.switchEmployee(emp.id)
  if (!showChat.value) router.push('/')
}

// ── 会话 ──
function newChat() {
  if (chat.isStreaming) return
  chat.newSession()
  sideOpen.value = false
  if (!showChat.value) router.push('/')
}

/** 点会话：切到归属员工（通常是当前员工）并载入这段对话 */
async function openSession(s) {
  if (chat.isStreaming) return
  sideOpen.value = false
  if (chat.currentEmployeeId !== s.employee_id) await chat.switchEmployee(s.employee_id)
  remember(s.employee_id || chat.currentEmployeeId)
  if (!showChat.value) router.push('/')
  await chat.loadMessages(s.session_id)
}

function openCurrentEmployeeDetail() {
  const emp = currentEmployee.value
  if (!emp || emp.builtin) return
  router.push({ name: 'EmployeeDetail', params: { employeeId: emp.id } })
}

/** 时间口径：今天只给时:分，今年给 月/日，更早补年份 */
function sessionTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const now = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`
  if (d.toDateString() === now.toDateString()) return hm
  const md = `${d.getMonth() + 1}/${d.getDate()}`
  return d.getFullYear() === now.getFullYear() ? `${md} ${hm}` : `${d.getFullYear()}/${md}`
}

// ── 空态快捷问题：完全由员工详情里自行配置，没有配置就不展示，点了直接发 ──
const suggestions = computed(() => currentEmployee.value?.quick_prompts || [])

async function sendSuggestion(text) {
  if (chat.isStreaming || !currentEmployee.value) return
  await chat.sendMessage(text)
}

const messagesEnd = ref(null)
const scrollEl = ref(null)
watch(
  () => [chat.messages.length, chat.messages.at(-1)?.content?.length],
  async () => {
    await nextTick()
    messagesEnd.value?.scrollIntoView({ behavior: 'smooth' })
  }
)

onMounted(async () => {
  document.addEventListener('click', closeEmpMenu)
  if (!auth.isLoggedIn) return
  await loadEmployees()

  // ?employee=<id> 之类的外部跳转（员工库「进入对话」）先定员工
  const wantEmployee = route.query.employee
  if (wantEmployee && employees.value.some((e) => e.id === wantEmployee)) {
    chat.currentEmployeeId = wantEmployee
  }

  const sid = route.query.session || route.params.sessionId
  if (sid) {
    // 从旧链接 /chat/:sessionId 进来：先加载会话，再按归属员工校正左栏
    await chat.loadMessages(sid)
    await chat.loadSessions()
    const s = chat.sessions.find((x) => x.session_id === sid)
    if (s?.employee_id) chat.currentEmployeeId = s.employee_id
    await chat.loadSessions(chat.currentEmployeeId)
  } else {
    await chat.loadSessions(chat.currentEmployeeId)
  }
})

watch(() => route.query.session, async (sid) => {
  if (sid && sid !== chat.currentSessionId) await chat.loadMessages(sid)
})

// 从员工库点「进入对话」回来：组件不卸载，需要在同一个实例里切换员工
watch(() => route.query.employee, async (id) => {
  if (!id || id === chat.currentEmployeeId) return
  if (!employees.value.some((e) => e.id === id)) return
  remember(id)
  await chat.switchEmployee(id)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', closeEmpMenu)
  if (sessionErrorTimer) clearTimeout(sessionErrorTimer)
})

// 路由变化时收起窄屏抽屉
watch(() => route.fullPath, () => { sideOpen.value = false })

// 从员工详情/员工库返回时刷新列表（详情里可能改了名称/头像/职责）
watch(() => route.path, (p) => {
  if (!auth.isLoggedIn) return
  if (p === '/' || p.startsWith('/employees')) loadEmployees()
})
</script>

<template>
  <div class="aw-layout">
    <div v-if="sideOpen" class="aw-side-mask" @click="sideOpen = false"></div>
    <!-- ==================== 左栏：新对话 + 员工 + 当前员工的会话 ==================== -->
    <aside class="aw-side" :class="{ 'aw-side-open': sideOpen }">
      <router-link to="/" class="aw-brand">
        <span class="aw-brand-badge"><img class="brand-badge-img" src="/favicon.svg" alt="Hermsgx 小狗" /></span>
        <span class="aw-brand-name">Hermsgx</span>
        <span class="aw-brand-ver">BETA</span>
      </router-link>

      <!-- 主操作：新对话（当前员工） -->
      <button
        class="aw-side-new"
        type="button"
        :disabled="chat.isStreaming || !employees.length"
        @click="newChat"
      >
        <AppIcon name="plus" :size="15" />
        <span>新对话</span>
      </button>

      <!-- 员工切换（单行，列表过长时内部滚动） -->
      <div class="aw-sec aw-sec-emp">
        <div class="aw-sec-head">
          <span class="aw-sec-title">员工</span>
          <span class="aw-sec-acts">
            <button class="aw-zone-act" type="button" title="新建数字员工" @click="showCreate = true">
              <AppIcon name="plus" :size="13" />
            </button>
            <router-link to="/employees" class="aw-zone-act" title="数字员工库">
              <AppIcon name="chevron-right" :size="13" />
            </router-link>
          </span>
        </div>

        <div class="aw-emp-list">
          <div
            v-for="g in orderedEmployees"
            :key="g.id"
            class="aw-emp"
            :class="{ on: g.id === chat.currentEmployeeId }"
          >
            <button
              class="aw-emp-row"
              :disabled="chat.isStreaming"
              :title="`${g.name} · ${g.desc || '通用数字员工'}`"
              @click="pickEmployee(g)"
              @contextmenu.prevent="togglePin(g.id)"
            >
              <span class="aw-emp-ava" :class="{ 'aw-avatar-img': !!avatarSrc(g.emoji) }">
                <img v-if="avatarSrc(g.emoji)" :src="avatarSrc(g.emoji)" alt="" />
                <template v-else>{{ g.emoji || (g.name || '?').slice(0, 1) }}</template>
                <i class="aw-online" title="在岗"></i>
              </span>
              <span class="aw-emp-name">{{ g.name }}</span>
              <AppIcon v-if="pinned.includes(g.id)" class="aw-emp-pin" name="star" :size="10" />
            </button>

            <button
              v-if="!g.builtin"
              class="aw-emp-more"
              type="button"
              title="更多操作"
              @click.stop="toggleEmpMenu(g.id)"
            >⋯</button>

            <div v-if="openEmpMenu === g.id" class="aw-emp-menu" @click.stop>
              <button class="aw-emp-menu-item" @click="openEmployeeDetail(g)">
                <AppIcon name="info" :size="13" /><span>员工详情</span>
              </button>
              <button class="aw-emp-menu-item" @click="menuPinEmployee(g)">
                <AppIcon name="star" :size="13" /><span>{{ pinned.includes(g.id) ? '取消置顶' : '置顶' }}</span>
              </button>
              <div class="aw-emp-menu-sep"></div>
              <button
                class="aw-emp-menu-item aw-emp-menu-danger"
                :disabled="chat.isStreaming"
                @click="menuDeleteEmployee(g)"
              >
                <AppIcon name="x" :size="13" /><span>删除</span>
              </button>
            </div>
          </div>

          <p v-if="!employees.length && !loadingEmployees" class="aw-sec-empty">还没有数字员工</p>
        </div>
      </div>

      <!-- 当前员工的会话：按时间分组，支持搜索 -->
      <div class="aw-sec aw-sec-sess">
        <div class="aw-sec-head">
          <span class="aw-sec-title">
            会话
            <i v-if="currentSessions.length" class="aw-sec-count">{{ currentSessions.length }}</i>
          </span>
          <span class="aw-sec-acts">
            <button
              class="aw-zone-act"
              :class="{ 'aw-zone-act-on': sessionSearchOpen }"
              type="button"
              title="搜索会话"
              @click="toggleSessionSearch"
            >
              <AppIcon name="search" :size="13" />
            </button>
          </span>
        </div>

        <div v-if="sessionSearchOpen" class="aw-sess-search">
          <AppIcon name="search" :size="12" />
          <input
            ref="sessionSearchEl"
            v-model="sessionKeyword"
            placeholder="搜索当前员工的会话…"
            autocomplete="off"
            @keydown.esc="toggleSessionSearch"
          />
          <button
            v-if="sessionKeyword"
            class="aw-sess-search-clear"
            type="button"
            title="清空"
            @click="sessionKeyword = ''"
          >
            <AppIcon name="x" :size="11" />
          </button>
        </div>

        <p v-if="sessionError" class="aw-sess-error">{{ sessionError }}</p>

        <div class="aw-sess-list">
          <template v-if="sessionGroups.length">
            <div v-for="grp in sessionGroups" :key="grp.key" class="aw-sess-group">
              <p class="aw-sess-group-label">
                <span>{{ grp.label }}</span>
                <i>{{ grp.items.length }}</i>
              </p>
              <template v-for="s in grp.items" :key="s.session_id">
                <div v-if="renamingSessionId === s.session_id" class="aw-sess aw-sess-editing">
                  <input
                    v-model="renameDraft"
                    class="aw-sess-rename"
                    maxlength="100"
                    placeholder="会话名称（留空恢复自动标题）"
                    @click.stop
                    @keydown.enter.prevent="commitRename(s)"
                    @keydown.esc.prevent="cancelRename"
                    @blur="commitRename(s)"
                  />
                </div>
                <button
                  v-else
                  class="aw-sess"
                  :class="{ 'aw-sess-on': s.session_id === chat.currentSessionId, 'aw-sess-pinned': s.pinned }"
                  :disabled="chat.isStreaming"
                  :title="s.title || '未命名会话'"
                  @click="openSession(s)"
                >
                  <AppIcon class="aw-sess-ico" :name="s.pinned ? 'star' : 'chat'" :size="13" />
                  <span class="aw-sess-title">{{ s.title || '未命名会话' }}</span>
                  <span class="aw-sess-time">{{ sessionTime(s.created_at) }}</span>
                  <span class="aw-sess-acts">
                    <span
                      class="aw-sess-act"
                      :class="{ on: s.pinned }"
                      :title="s.pinned ? '取消置顶' : '置顶会话'"
                      role="button"
                      @click.stop="togglePinSession(s)"
                    >
                      <AppIcon name="star" :size="11" />
                    </span>
                    <span
                      class="aw-sess-act"
                      title="重命名会话"
                      role="button"
                      @click.stop="startRename(s)"
                    >
                      <AppIcon name="edit" :size="11" />
                    </span>
                    <span class="aw-sess-act aw-sess-act-del" title="删除会话" role="button" @click.stop="askDeleteSession(s)">
                      <AppIcon name="x" :size="11" />
                    </span>
                  </span>
                </button>
              </template>
            </div>
          </template>
          <p v-else-if="sessionKeyword.trim()" class="aw-sec-empty">没有匹配的会话</p>
          <p v-else class="aw-sess-empty">
            {{ currentEmployee ? `还没有与「${currentEmployee.name}」的对话` : '还没有对话' }}
          </p>
        </div>
      </div>

      <!-- 次级入口 -->
      <nav class="aw-nav">
        <router-link to="/agents" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/agents' }">
          <AppIcon name="users" :size="15" /><span>员工名册</span>
        </router-link>
        <router-link to="/graphclaw?tab=tasks" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/graphclaw' && route.query.tab === 'tasks' }">
          <AppIcon name="clock" :size="15" /><span>自动化</span>
        </router-link>
        <router-link to="/graphclaw?tab=skills" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/graphclaw' && route.query.tab === 'skills' }">
          <AppIcon name="plug" :size="15" /><span>技能连接器</span>
        </router-link>
        <router-link to="/memory" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/memory' }">
          <AppIcon name="memory" :size="15" /><span>记忆</span>
        </router-link>
      </nav>

      <div class="aw-user">
        <template v-if="auth.isLoggedIn">
          <span class="aw-user-avatar">{{ (auth.nickname || auth.username || 'U').slice(0, 1) }}</span>
          <span class="aw-user-name">{{ auth.nickname || auth.username }}</span>
          <ThemeToggle />
          <button class="aw-user-act" title="退出登录" @click="auth.logout(); router.push('/')">退出</button>
        </template>
        <template v-else>
          <span class="aw-user-avatar">?</span>
          <span class="aw-user-name">未登录</span>
          <ThemeToggle />
          <router-link to="/login" class="aw-user-act">登录</router-link>
        </template>
      </div>
    </aside>

    <!-- ==================== 主区 ==================== -->
    <main class="aw-main">
      <!-- 窄屏（≤768px）顶栏：左栏收成抽屉，这里提供开关 -->
      <div class="aw-mobile-bar">
        <button class="aw-mobile-menu" type="button" title="打开菜单" aria-label="打开菜单" @click="sideOpen = true">
          <AppIcon name="menu" :size="18" />
        </button>
        <span class="aw-mobile-title">Hermsgx</span>
      </div>

      <!-- 子视图（自动化 / 技能连接器 / 员工库 / 员工详情 / 记忆 / 员工名册）独立滚动区：
           .aw-main 本身 overflow:hidden，这里必须允许纵向滚动，否则下方内容被裁切看不见 -->
      <div v-if="!showChat" class="aw-route">
        <router-view />
      </div>

      <!-- 一个数字员工都没有：先造一个，或去员工名册找定制化员工 -->
      <div v-else-if="!loadingEmployees && !employees.length" class="aw-noemp">
        <div class="aw-noemp-badge"><AppIcon name="users" :size="22" /></div>
        <h1 class="aw-noemp-title">还没有数字员工</h1>
        <p class="aw-noemp-sub">
          数字员工由你装配技能组成，随时可以新建。需要法律咨询、案例检索与文书生成，
          去员工名册找定制化的法律助手。
        </p>
        <div class="aw-noemp-acts">
          <button class="aw-noemp-main" @click="showCreate = true">
            <AppIcon name="plus" :size="13" /><span>新建数字员工</span>
          </button>
          <router-link to="/agents" class="aw-noemp-ghost">去员工名册 →</router-link>
        </div>
      </div>

      <template v-else-if="employees.length">
        <!-- 顶栏：当前员工 + 当前会话标题（新对话时显示职责） -->
        <header class="aw-top">
          <div class="aw-top-emp">
            <span class="aw-emp-avatar" :class="{ 'aw-avatar-img': !!avatarSrc(currentEmployee?.emoji) }">
              <img v-if="avatarSrc(currentEmployee?.emoji)" :src="avatarSrc(currentEmployee?.emoji)" alt="" />
              <template v-else>{{ currentEmployee?.emoji || (currentEmployee?.name || 'H').slice(0, 1) }}</template>
            </span>
            <div class="aw-top-meta">
              <b class="aw-top-name">{{ currentEmployee?.name || '数字员工' }}</b>
              <span class="aw-top-sub" :title="currentSessionTitle || currentEmployee?.desc || ''">
                {{ currentSessionTitle || currentEmployee?.desc || '通用数字员工，随时待命' }}
              </span>
            </div>
          </div>
          <div class="aw-top-acts">
            <button class="aw-top-new" :disabled="chat.isStreaming" @click="newChat">
              <AppIcon name="plus" :size="13" /><span>新对话</span>
            </button>
          </div>
        </header>

        <!-- 消息区 -->
        <div ref="scrollEl" class="aw-scroll">
          <!-- 空态：我是谁；快捷问题只在员工详情里配置过才展示 -->
          <div v-if="!chat.messages.length" class="aw-empty">
            <div class="aw-empty-avatar" :class="{ 'aw-avatar-img': !!avatarSrc(currentEmployee?.emoji) }">
              <img v-if="avatarSrc(currentEmployee?.emoji)" :src="avatarSrc(currentEmployee?.emoji)" alt="" />
              <template v-else>{{ currentEmployee?.emoji || (currentEmployee?.name || 'H').slice(0, 1) }}</template>
            </div>
            <div class="aw-empty-tag">
              <AppIcon name="sparkles" :size="11" />
              <span>数字员工 · Hermes 底座</span>
            </div>
            <h1 class="aw-empty-title">{{ currentEmployee?.name || '数字员工' }}</h1>
            <p class="aw-empty-sub">{{ currentEmployee?.desc || '通用数字员工，随时待命' }}</p>

            <template v-if="suggestions.length">
              <p class="aw-empty-label">可以这样开始</p>
              <div class="aw-suggests">
                <button v-for="q in suggestions" :key="q" class="aw-suggest" @click="sendSuggestion(q)">
                  <AppIcon class="aw-suggest-ico" name="chat" :size="13" />
                  <span>{{ q }}</span>
                  <AppIcon class="aw-suggest-arrow" name="arrow-right" :size="12" />
                </button>
              </div>
            </template>
            <button
              v-else-if="currentEmployee && !currentEmployee.builtin"
              class="aw-empty-hint"
              type="button"
              @click="openCurrentEmployeeDetail"
            >
              <AppIcon name="sparkles" :size="12" />
              <span>在员工详情中配置专属快捷问题</span>
              <AppIcon name="chevron-right" :size="12" />
            </button>
          </div>

          <!-- 对话流 -->
          <div v-else class="aw-thread">
            <ChatMessage v-for="(m, i) in chat.messages" :key="i" :message="m" :emoji="currentEmployee?.emoji" />
            <div ref="messagesEnd"></div>
          </div>
        </div>

        <!-- 崩溃/断线恢复 -->
        <div v-if="chat.canContinue && !chat.isStreaming && !chat.pendingInterrupt" class="aw-continue">
          <button @click="chat.continueGeneration()">
            <AppIcon name="rotate" :size="13" /><span>继续生成（上次回答因中断未完成）</span>
          </button>
        </div>

        <InterruptCard />
        <ChatInput v-if="!chat.pendingInterrupt" :placeholder="`给${currentEmployee?.name || '数字员工'}下达任务…`" />
      </template>
    </main>

    <EmployeeCreateModal
      :open="showCreate"
      :existing="employees.map((e) => e.name)"
      @close="showCreate = false"
      @created="onEmployeeCreated"
    />

    <ConfirmDialog
      :open="!!pendingDeleteSession"
      title="删除会话"
      message="确定删除这个会话？"
      confirm-text="删除"
      @cancel="pendingDeleteSession = null"
      @confirm="confirmDeleteSession"
    />

    <ConfirmDialog
      :open="!!pendingDeleteEmployee"
      title="删除数字员工"
      :message="pendingDeleteEmployee ? `确认删除数字员工「${pendingDeleteEmployee.name}」？将同时删除该员工的全部会话记录，不可恢复。${deleteEmpError}` : ''"
      confirm-text="删除"
      :loading="deletingEmployee"
      @cancel="cancelDeleteEmployee"
      @confirm="confirmDeleteEmployee"
    />
  </div>
</template>

<style scoped>
.aw-layout {
  display: flex;
  height: 100vh;
  min-height: 520px;
  background: var(--bg);
}

/* ── 左栏 ── */
.aw-side {
  width: 248px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 12px 12px;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border);
  overflow: hidden;
}

.aw-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 2px 6px 0;
  text-decoration: none;
}
.aw-brand-badge {
  width: 28px; height: 28px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  background: var(--brand-grad);
  box-shadow: 0 2px 6px rgba(67, 83, 232, 0.28);
  color: #fff; font-weight: 700; font-size: 14px;
}
.aw-brand-name {
  font-family: 'Noto Serif SC', Georgia, serif;
  font-weight: 700; color: var(--text); font-size: 16px;
}
.aw-brand-ver {
  font-size: 9px; font-weight: 600; letter-spacing: .06em;
  padding: 1px 5px; border-radius: 4px;
  color: var(--text-muted); border: 1px solid var(--border);
}

/* 主操作：新对话（白底轻浮起，hover 上浅靛蓝） */
.aw-side-new {
  width: 100%;
  display: flex; align-items: center; gap: 8px;
  height: 38px; padding: 0 12px;
  border: 1px solid var(--border-strong); border-radius: 10px;
  background: var(--bg); color: var(--text);
  font-size: 13.5px; font-weight: 600; font-family: inherit;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition: background-color .12s, border-color .12s, color .12s, box-shadow .12s;
}
.aw-side-new svg { color: var(--text-secondary); transition: color .12s; }
.aw-side-new:hover:not(:disabled) {
  background: var(--accent-soft); border-color: var(--accent-ring);
  color: var(--nav-active); box-shadow: var(--shadow-md);
}
.aw-side-new:hover:not(:disabled) svg { color: var(--nav-active); }
.aw-side-new:disabled { opacity: .45; cursor: not-allowed; box-shadow: none; }

/* 分区（员工 / 会话） */
.aw-sec { display: flex; flex-direction: column; min-height: 0; }
.aw-sec-emp { flex-shrink: 0; }
.aw-sec-sess { flex: 1; }
.aw-sec-head {
  display: flex; align-items: center; justify-content: space-between;
  min-height: 26px;
  padding: 0 6px 0 8px;
  margin-bottom: 4px;
}
.aw-sec-title {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11px; font-weight: 600; letter-spacing: .08em;
  color: var(--text-muted);
}
.aw-sec-count {
  font-style: normal;
  min-width: 17px; height: 17px; line-height: 17px;
  padding: 0 5px; border-radius: 999px;
  background: var(--bg-tertiary); color: var(--text-muted);
  font-size: 10px; font-weight: 600; text-align: center;
  letter-spacing: 0;
  font-variant-numeric: tabular-nums;
}
.aw-sec-acts { display: flex; align-items: center; gap: 1px; }
.aw-zone-act {
  display: inline-flex; align-items: center; justify-content: center;
  border: none; background: none; cursor: pointer;
  color: var(--text-muted); font-size: 14px; line-height: 1;
  padding: 4px; border-radius: 6px; text-decoration: none;
  transition: color .12s, background-color .12s;
}
.aw-zone-act:hover { color: var(--text); background: var(--bg-tertiary); }
.aw-zone-act-on { color: var(--nav-active); background: var(--accent-soft); }
.aw-sec-empty {
  margin: 0; padding: 6px 8px;
  font-size: 12px; line-height: 1.6; color: var(--text-muted);
}

/* ── 员工切换（单行：头像 + 名字） ── */
.aw-emp-list {
  display: flex; flex-direction: column; gap: 2px;
  max-height: 32vh;
  overflow-y: auto; overflow-x: hidden;
  padding: 0 2px 2px;
  min-width: 0;
}
.aw-emp { position: relative; border-radius: 9px; }
.aw-emp-row {
  width: 100%;
  display: flex; align-items: center; gap: 8px;
  padding: 6px 30px 6px 7px;
  border: none; border-radius: 9px;
  background: transparent; cursor: pointer; text-align: left;
  font-family: inherit;
  transition: background-color .12s, box-shadow .12s;
}
.aw-emp-row:hover { background: var(--accent-soft); }
.aw-emp.on .aw-emp-row {
  background: var(--accent-soft-strong);
  box-shadow: inset 0 0 0 1px var(--accent-ring);
}
.aw-emp-ava {
  position: relative;
  width: 26px; height: 26px; border-radius: 50%; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 12px; font-weight: 600;
  background: linear-gradient(135deg, #97a0cf, #5b6494);
}
.aw-emp-ava.aw-avatar-img,
.aw-emp-avatar.aw-avatar-img,
.aw-empty-avatar.aw-avatar-img { background: none; }
.aw-emp-ava img,
.aw-emp-avatar img,
.aw-empty-avatar img {
  width: 100%; height: 100%; border-radius: 50%;
  object-fit: cover; display: block;
}
.aw-online {
  position: absolute; right: -2px; bottom: -2px;
  width: 9px; height: 9px; border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 0 2px var(--bg-secondary);
}
.aw-emp.on .aw-online { box-shadow: 0 0 0 2px var(--bg); }
.aw-emp-name {
  flex: 1; min-width: 0;
  font-size: 13px; font-weight: 500; color: var(--text);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.aw-emp.on .aw-emp-name { color: var(--nav-active); font-weight: 600; }
.aw-emp-pin { font-style: normal; font-size: 9px; color: var(--text-muted); }

/* 员工右上角「⋯」菜单按钮 + 下拉菜单（员工详情 / 置顶 / 删除） */
.aw-emp-more {
  position: absolute; top: 50%; right: 5px; transform: translateY(-50%);
  display: flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; padding: 0;
  border: none; border-radius: 6px;
  background: transparent; color: var(--text-muted);
  font-size: 15px; line-height: 1; font-family: inherit;
  cursor: pointer; opacity: 0;
  transition: opacity .12s, background-color .12s, color .12s;
}
.aw-emp:hover .aw-emp-more,
.aw-emp.on .aw-emp-more,
.aw-emp-more:focus-visible { opacity: 1; }
.aw-emp-more:hover { background: var(--bg-tertiary); color: var(--text); }
.aw-emp-menu {
  position: absolute; top: 36px; right: 6px; z-index: 30;
  min-width: 142px; padding: 4px;
  display: flex; flex-direction: column; gap: 1px;
  border: 1px solid var(--border); border-radius: 10px;
  background: var(--bg); box-shadow: var(--shadow-lg);
}
.aw-emp-menu-item {
  display: flex; align-items: center; gap: 7px;
  width: 100%; padding: 7px 9px;
  border: none; border-radius: 7px; background: transparent;
  color: var(--text-secondary); font-size: 12.5px; font-family: inherit;
  cursor: pointer; text-align: left; white-space: nowrap;
  transition: background-color .12s, color .12s;
}
.aw-emp-menu-item:hover { background: var(--accent-soft); color: var(--text); }
.aw-emp-menu-item:disabled { opacity: .4; cursor: not-allowed; }
.aw-emp-menu-sep { height: 1px; margin: 3px 4px; background: var(--border); }
.aw-emp-menu-danger { color: #ef4444; }
.aw-emp-menu-danger:hover { background: rgba(239, 68, 68, .1); color: #ef4444; }

/* ── 会话列表：按时间分组，当前会话高亮 ── */
.aw-sess-search {
  display: flex; align-items: center; gap: 6px;
  height: 32px; padding: 0 8px; margin: 0 2px 6px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg); color: var(--text-muted);
  transition: border-color .12s, box-shadow .12s;
}
.aw-sess-search:focus-within {
  border-color: var(--primary-light);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.aw-sess-search input {
  flex: 1; min-width: 0;
  border: none; outline: none; background: transparent;
  color: var(--text); font-size: 12px; font-family: inherit;
}
.aw-sess-search input::placeholder { color: var(--text-muted); }
.aw-sess-search-clear {
  display: inline-flex; align-items: center; justify-content: center;
  padding: 2px; border: none; border-radius: 4px;
  background: transparent; color: var(--text-muted); cursor: pointer;
}
.aw-sess-search-clear:hover { color: var(--text); background: var(--bg-tertiary); }

.aw-sess-list {
  flex: 1; min-height: 0;
  overflow-y: auto; overflow-x: hidden;
  display: flex; flex-direction: column; gap: 10px;
  padding: 0 2px 4px;
  min-width: 0;
}
.aw-sess-group { display: flex; flex-direction: column; gap: 1px; }
.aw-sess-group-label {
  display: flex; align-items: center; justify-content: space-between;
  margin: 0; padding: 0 8px 3px;
  font-size: 10.5px; font-weight: 600; letter-spacing: .04em;
  color: var(--text-muted);
}
.aw-sess-group-label i {
  font-style: normal; font-weight: 500; color: var(--text-muted); opacity: .7;
  font-variant-numeric: tabular-nums;
}
/* 会话项：图标 + 标题 + 时间；hover 上浅靛蓝，当前会话加左侧主色条 */
.aw-sess {
  position: relative;
  width: 100%;
  display: flex; align-items: center; gap: 7px;
  padding: 7px 8px;
  border: none; border-radius: 8px;
  background: none; cursor: pointer; text-align: left;
  font-family: inherit;
  transition: background-color .12s, box-shadow .12s;
}
.aw-sess:hover { background: var(--accent-soft); }
.aw-sess.aw-sess-on {
  background: var(--accent-soft-strong);
  box-shadow: inset 2px 0 0 var(--primary);
}
.aw-sess-ico { color: var(--text-muted); flex-shrink: 0; }
.aw-sess-on .aw-sess-ico { color: var(--primary); }
.aw-sess-title {
  flex: 1; min-width: 0;
  font-size: 12.5px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.aw-sess-on .aw-sess-title { color: var(--nav-active); font-weight: 500; }
.aw-sess-time {
  font-size: 10px; color: var(--text-muted); flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}
.aw-sess-del {
  position: absolute; right: 6px; top: 50%; transform: translateY(-50%);
  display: flex; align-items: center; justify-content: center;
  width: 18px; height: 18px;
  border-radius: 5px; color: var(--text-muted);
  background: var(--bg-secondary); opacity: 0;
  transition: opacity .12s, color .12s;
}
.aw-sess:hover .aw-sess-del { opacity: 1; }
.aw-sess-del:hover { color: #ef4444; }
.aw-sess:hover .aw-sess-time { opacity: 0; }

/* 会话 hover 操作：置顶 / 重命名 / 删除（替代仅有的单个删除入口） */
.aw-sess-acts {
  position: absolute; right: 5px; top: 50%; transform: translateY(-50%);
  display: flex; align-items: center; gap: 1px;
  opacity: 0; pointer-events: none;
  transition: opacity .12s;
}
.aw-sess:hover .aw-sess-acts,
.aw-sess:focus-visible .aw-sess-acts { opacity: 1; pointer-events: auto; }
.aw-sess-act {
  display: flex; align-items: center; justify-content: center;
  width: 19px; height: 19px; border-radius: 5px;
  color: var(--text-muted); background: var(--bg-secondary);
  cursor: pointer;
}
.aw-sess-act:hover { color: var(--text); background: var(--bg-tertiary); }
.aw-sess-act.on { color: var(--nav-active); }
.aw-sess-act-del:hover { color: #ef4444; }
.aw-sess-pinned .aw-sess-ico { color: var(--nav-active); }

/* 行内重命名 */
.aw-sess-editing {
  background: var(--bg);
  box-shadow: inset 0 0 0 1px var(--accent-ring);
  cursor: default;
  padding: 4px 6px;
}
.aw-sess-rename {
  flex: 1; min-width: 0; height: 24px; padding: 0 6px;
  border: none; border-radius: 5px; background: transparent;
  color: var(--text); font-size: 12.5px; font-family: inherit; outline: none;
}
.aw-sess-error { margin: 0 4px 6px; font-size: 11.5px; color: #dc2626; }
.aw-sess-empty {
  margin: 0; padding: 8px;
  font-size: 12px; line-height: 1.65; color: var(--text-muted);
}

/* 次级入口 = .wb-nav-item 原样 */
.aw-nav {
  display: flex; flex-direction: column; gap: 2px;
  padding: 6px 0 0;
  border-top: 1px solid var(--border);
}
.aw-nav-item {
  display: flex; align-items: center; gap: 9px;
  font-size: 13.5px; color: var(--text-secondary);
  text-decoration: none; padding: 8px 10px; border-radius: 8px;
  transition: background-color .12s, color .12s;
}
/* 图标压到 70% 透明：文字是主体，图标只做识别锚点，不用彩色抢眼 */
.aw-nav-item :deep(svg) { opacity: .7; transition: opacity .12s; }
.aw-nav-item:hover :deep(svg) { opacity: 1; }
.aw-nav-item:hover { color: var(--nav-active); background: var(--accent-soft); }
.aw-nav-on { color: var(--nav-active); background: var(--accent-soft-strong); font-weight: 600; }
.aw-nav-on :deep(svg) { opacity: 1; }

.aw-user {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 8px 0; border-top: 1px solid var(--border);
}
/* 用户头像 = .wb-user-avatar：渐变黑圆形 */
.aw-user-avatar {
  width: 28px; height: 28px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 600; color: #fff;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  flex-shrink: 0;
}
.aw-user-name {
  flex: 1; min-width: 0; font-size: 13px; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.aw-user-act {
  border: none; background: none; cursor: pointer;
  font-size: 11px; color: var(--text-muted); font-family: inherit;
  text-decoration: none;
}
.aw-user-act:hover { color: var(--text); }

/* ── 主区 ── */
.aw-main {
  flex: 1; min-width: 0;
  display: flex; flex-direction: column;
  background: var(--bg);
  overflow: hidden;
}

/* 嵌套子视图滚动容器：flex:1 + min-height:0 撑满主区，内容超出时纵向滚动 */
.aw-route {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

.aw-top {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px;
  padding: 9px 20px;
  border-bottom: 1px solid var(--border);
  background: var(--bg);
}
.aw-top-emp { display: flex; align-items: center; gap: 10px; min-width: 0; }
.aw-emp-avatar {
  width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 13px; font-weight: 600;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
}
.aw-top-meta { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.aw-top-name {
  font-size: 13.5px; color: var(--text); font-weight: 600; line-height: 1.35;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.aw-top-sub {
  font-size: 11.5px; color: var(--text-muted); line-height: 1.35;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.aw-top-acts { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.aw-top-new {
  flex-shrink: 0;
  display: flex; align-items: center; gap: 5px;
  height: 32px; padding: 0 12px; border-radius: 9px;
  border: 1px solid var(--border-strong); background: var(--bg);
  color: var(--text-secondary); font-size: 12.5px; font-family: inherit;
  cursor: pointer;
  transition: color .12s, background-color .12s, border-color .12s;
}
.aw-top-new:hover:not(:disabled) {
  color: var(--nav-active); border-color: var(--accent-ring); background: var(--accent-soft);
}
.aw-top-new:disabled { opacity: .45; cursor: not-allowed; }

/* ── 空态：一个数字员工都没有（引导新建 / 去员工名册） ── */
.aw-noemp {
  flex: 1;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; padding: 40px 24px;
  background: var(--bg);
}
.aw-noemp-badge {
  width: 46px; height: 46px; border-radius: 13px;
  display: flex; align-items: center; justify-content: center;
  color: var(--text-secondary);
  background: var(--bg-tertiary);
}
.aw-noemp-title {
  margin: 14px 0 0;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 21px; font-weight: 700; color: var(--text);
}
.aw-noemp-sub {
  margin: 8px 0 0; max-width: 460px;
  font-size: 13.5px; line-height: 1.7; color: var(--text-secondary);
}
.aw-noemp-acts { display: flex; align-items: center; gap: 12px; margin-top: 22px; }
.aw-noemp-main {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 8px 16px; border-radius: 9px;
  border: none; background: var(--primary); color: #fff;
  font-size: 13px; font-family: inherit; font-weight: 500; cursor: pointer;
}
.aw-noemp-main:hover { opacity: .88; }
.aw-noemp-ghost {
  font-size: 13px; color: var(--text-secondary); text-decoration: none;
}
.aw-noemp-ghost:hover { color: var(--nav-active); }

.aw-scroll { flex: 1; overflow-y: auto; }

.aw-empty {
  min-height: 100%;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; padding: 44px 20px 32px;
  background: radial-gradient(520px 320px at 50% 36%, var(--accent-soft), transparent 72%);
}
/* 空态头像：头像图做成圆形 + 光环描边；emoji 兜底走渐变圆角块 */
.aw-empty-avatar {
  width: 64px; height: 64px; border-radius: 18px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 24px; font-weight: 700;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  box-shadow: 0 10px 26px rgba(30, 36, 64, 0.14);
}
.aw-empty-avatar.aw-avatar-img {
  border-radius: 50%;
  background: var(--bg);
  box-shadow: 0 0 0 1px var(--border-strong), 0 10px 26px rgba(30, 36, 64, 0.14);
}
.aw-empty-tag {
  display: inline-flex; align-items: center; gap: 5px;
  margin-top: 16px; padding: 3px 10px;
  border: 1px solid var(--accent-ring); border-radius: 999px;
  background: var(--accent-soft);
  color: var(--nav-active); font-size: 10.5px; font-weight: 600;
  letter-spacing: .03em;
}
.aw-empty-title {
  margin: 8px 0 0;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 26px; font-weight: 700; letter-spacing: -.01em; color: var(--text);
}
/* 副标题用 68% 墨色：和标题拉开层级但不发虚 */
.aw-empty-sub {
  margin: 7px 0 0;
  max-width: 480px;
  font-size: 13.5px; line-height: 1.65;
  color: var(--text-secondary);
}
.aw-empty-label {
  margin: 26px 0 10px;
  font-size: 11.5px; font-weight: 600; letter-spacing: .04em;
  color: var(--text-muted);
}
.aw-suggests { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; max-width: 640px; }
/* 快捷问题：白底卡片感 + hover 上浅靛蓝、箭头右移 */
.aw-suggest {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 9px 13px; border-radius: 10px;
  border: 1px solid var(--border-strong); background: var(--bg);
  color: var(--text-secondary); font-size: 12.5px; font-family: inherit;
  cursor: pointer; box-shadow: var(--shadow-sm);
  transition: background-color .12s, color .12s, border-color .12s, box-shadow .12s, transform .12s;
}
.aw-suggest-ico { color: var(--text-muted); transition: color .12s; }
.aw-suggest-arrow {
  color: var(--text-muted); opacity: .45;
  transition: opacity .12s, transform .12s, color .12s;
}
.aw-suggest:hover {
  color: var(--nav-active);
  background: var(--accent-soft);
  border-color: var(--accent-ring);
  box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}
.aw-suggest:hover .aw-suggest-ico { color: var(--nav-active); }
.aw-suggest:hover .aw-suggest-arrow { opacity: 1; transform: translateX(2px); color: var(--nav-active); }
.aw-empty-hint {
  display: inline-flex; align-items: center; gap: 5px;
  margin-top: 22px;
  padding: 6px 10px;
  border: none; border-radius: 8px;
  background: transparent; color: var(--text-muted);
  font-size: 12px; font-family: inherit;
  cursor: pointer;
  transition: color .12s, background-color .12s;
}
.aw-empty-hint:hover { color: var(--nav-active); background: var(--accent-soft); }

.aw-thread { max-width: 860px; margin: 0 auto; padding-bottom: 12px; }

.aw-continue { display: flex; justify-content: center; padding: 6px 0; }
.aw-continue button {
  display: flex; align-items: center; gap: 6px;
  padding: 7px 14px; border-radius: 999px; border: none;
  background: var(--primary); color: #fff;
  font-size: 12px; font-family: inherit; cursor: pointer;
}

@media (max-width: 860px) {
  .aw-side { width: 216px; }
}

/* 窄屏：左栏收成抽屉，主区吃满宽度（对齐 ChatGPT / Claude 移动端） */
.aw-mobile-bar { display: none; }
.aw-side-mask { display: none; }
@media (max-width: 768px) {
  .aw-mobile-bar {
    display: flex; align-items: center; gap: 8px; flex-shrink: 0;
    padding: 8px 12px;
    border-bottom: 1px solid var(--border);
    background: var(--bg);
  }
  .aw-mobile-menu {
    display: inline-flex; align-items: center; justify-content: center;
    width: 34px; height: 34px;
    border: 1px solid var(--border); border-radius: 9px;
    background: var(--bg); color: var(--text-secondary); cursor: pointer;
  }
  .aw-mobile-title {
    font-family: 'Noto Serif SC', Georgia, serif;
    font-weight: 700; font-size: 15px; color: var(--text);
  }
  .aw-side {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 60;
    width: 272px; max-width: 84vw;
    transform: translateX(-102%);
    transition: transform .2s ease;
    box-shadow: var(--shadow-lg);
  }
  .aw-side.aw-side-open { transform: translateX(0); }
  .aw-side-mask {
    display: block; position: fixed; inset: 0; z-index: 55;
    background: rgba(17, 20, 32, .36);
    backdrop-filter: blur(1px);
  }
}
</style>
