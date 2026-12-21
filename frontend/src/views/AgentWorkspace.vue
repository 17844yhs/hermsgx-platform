<script setup>
// 工作台主壳：左栏 = 数字员工（技能装配产物）→ 该数字员工的会话；主区 = 它的真实对话。
// 一个数字员工 = 一套技能组合，一个新对话 = 该数字员工的一个新实例（新的 session）。
// 定制化员工（法律员工）不在这里：它在员工名册，点进去是法律助手界面（/legal）。
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'
import { useChatStore } from '../stores/chat'
import { getDigitalEmployees } from '../api/employees'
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

// 子视图（员工库 / 定时任务 / 技能连接器）渲染在内容区，侧栏常驻
const showChat = computed(() => route.path === '/')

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

// ── 员工 ──
// 左栏结构 = 员工 → 该员工的会话（会话不再单独成栏，挂在归属员工下面）
const SESSION_PER_GROUP = 3   // 每个数字员工默认露 3 条会话，其余折叠
const SESSION_CURRENT = 5     // 当前员工多露两条，正在用的那段不用点开
const employees = ref([])
const loadingEmployees = ref(false)
const keyword = ref('')       // 一个搜索框同时搜员工名和会话标题
const expanded = ref([])      // 手动「展开更多」的员工 id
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

/** 排序：置顶 → 最近使用 → 内置 → 其余（保持后端返回顺序） */
const orderedEmployees = computed(() => {
  const rank = (e) => {
    if (pinned.value.includes(e.id)) return 0
    const r = recent.value.indexOf(e.id)
    if (r >= 0) return 1
    return e.builtin ? 2 : 3
  }
  return [...employees.value].sort((a, b) => rank(a) - rank(b))
})

/**
 * 左栏主体：员工 → 其会话。
 * - 搜索词命中员工名/职责/技能 → 该员工整组显示（会话全列）；
 * - 只命中会话标题 → 该员工只显示命中的会话；
 * - 都没命中 → 整组隐藏。
 */
const employeeGroups = computed(() => {
  const k = keyword.value.trim().toLowerCase()
  const groups = orderedEmployees.value.map((e) => {
    const own = chat.allSessions.filter((s) => s.employee_id === e.id)
    const hitEmp = !k || [e.name, e.desc, ...(e.skills || [])].join(' ').toLowerCase().includes(k)
    const sessions = hitEmp
      ? own
      : own.filter((s) => (s.title || '').toLowerCase().includes(k))
    return { ...e, sessions, hit: hitEmp || sessions.length > 0 }
  })
  return groups.filter((g) => g.hit)
})

/** 每组默认展示条数：当前员工多两条；点过「展开更多」就全展开 */
function groupLimit(group) {
  if (expanded.value.includes(group.id)) return Number.MAX_SAFE_INTEGER
  return group.id === chat.currentEmployeeId ? SESSION_CURRENT : SESSION_PER_GROUP
}

function shownSessions(group) {
  return group.sessions.slice(0, groupLimit(group))
}

function moreCount(group) {
  return Math.max(0, group.sessions.length - groupLimit(group))
}

function toggleExpand(id) {
  expanded.value = expanded.value.includes(id)
    ? expanded.value.filter((x) => x !== id)
    : [...expanded.value, id]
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
  await chat.switchEmployee(emp.id)
  if (!showChat.value) router.push('/')
}

function onEmployeeCreated(emp) {
  employees.value.push(emp)
  showCreate.value = false
  remember(emp.id)
  chat.switchEmployee(emp.id)
  if (!showChat.value) router.push('/')
}

// ── 会话 ──
function newChat() {
  if (chat.isStreaming) return
  chat.newSession()
  if (!showChat.value) router.push('/')
}

/** 点会话：归属员工可能不是当前员工，先切员工再载入这段对话 */
async function openSession(group, s) {
  if (chat.isStreaming) return
  if (chat.currentEmployeeId !== group.id) await chat.switchEmployee(group.id)
  remember(group.id)
  if (!showChat.value) router.push('/')
  await chat.loadMessages(s.session_id)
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

// ── 空态建议问题：按数字员工装配的技能给引导，点了直接发 ──
const suggestions = computed(() => {
  const skills = currentEmployee.value?.skills || []
  const first = skills[0]
  return [
    first ? `用 ${first} 帮我处理一个任务` : '帮我处理一件具体的事',
    `你能做什么？按能力列一下`,
  ]
})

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
</script>

<template>
  <div class="aw-layout">
    <!-- ==================== 左栏：员工 → 会话 ==================== -->
    <aside class="aw-side">
      <router-link to="/" class="aw-brand">
        <span class="aw-brand-badge">H</span>
        <span class="aw-brand-name">Hermsgx</span>
        <span class="aw-brand-ver">BETA</span>
      </router-link>

      <button @click="newChat" class="aw-new">
        <AppIcon name="plus" :size="15" />
        <span>新建对话</span>
      </button>

      <!-- 数字员工 → 它的会话：一个数字员工一张分组卡，会话列在它下面 -->
      <div class="aw-zone aw-zone-grow">
        <div class="aw-zone-head">
          <span>数字员工 · 会话</span>
          <span class="aw-zone-tools">
            <router-link to="/employees" class="aw-zone-act" title="数字员工库">
              <AppIcon name="chevron-right" :size="13" />
            </router-link>
            <button class="aw-zone-act" title="新建数字员工" @click="showCreate = true">
              <AppIcon name="plus" :size="13" />
            </button>
          </span>
        </div>

        <div v-if="employees.length > 3" class="aw-emp-search">
          <input v-model="keyword" placeholder="搜索数字员工 / 会话" />
          <AppIcon class="aw-search-ico" name="search" :size="13" />
        </div>

        <div class="aw-groups">
          <section
            v-for="g in employeeGroups"
            :key="g.id"
            class="aw-group"
            :class="{ 'aw-group-on': g.id === chat.currentEmployeeId }"
          >
            <!-- 数字员工行：头像 + 名字 + 职责；点它 = 切到它的新对话 -->
            <button
              class="aw-group-head"
              :disabled="chat.isStreaming"
              @click="pickEmployee(g)"
              @contextmenu.prevent="togglePin(g.id)"
            >
              <span class="aw-group-avatar">
                {{ (g.name || '?').slice(0, 1) }}
                <i class="aw-online" title="在岗"></i>
              </span>
              <span class="aw-group-meta">
                <b class="aw-group-name">
                  {{ g.name }}
                  <AppIcon v-if="pinned.includes(g.id)" class="aw-emp-pin" name="star" :size="9" />
                </b>
                <em class="aw-group-desc">{{ g.desc || '通用数字员工' }}</em>
              </span>
            </button>

            <!-- 该数字员工的会话：标题 + 时间，点开即切到它并载入这段对话 -->
            <div v-if="g.sessions.length" class="aw-group-sess">
              <button
                v-for="s in shownSessions(g)"
                :key="s.session_id"
                class="aw-sess"
                :class="{ 'aw-sess-on': s.session_id === chat.currentSessionId }"
                :disabled="chat.isStreaming"
                @click="openSession(g, s)"
              >
                <AppIcon class="aw-sess-ico" name="chat" :size="12" />
                <span class="aw-sess-title">{{ s.title }}</span>
                <span class="aw-sess-time">{{ sessionTime(s.created_at) }}</span>
                <span class="aw-sess-del" title="删除对话" @click.stop="askDeleteSession(s)">
                  <AppIcon name="x" :size="11" />
                </span>
              </button>

              <button
                v-if="moreCount(g) || expanded.includes(g.id)"
                class="aw-group-more"
                @click="toggleExpand(g.id)"
              >
                <AppIcon
                  class="aw-group-more-arrow"
                  :class="{ 'aw-flip': expanded.includes(g.id) }"
                  name="chevron-down"
                  :size="12"
                />
                {{ expanded.includes(g.id) ? '收起' : `展开更多 (${moreCount(g)})` }}
              </button>
            </div>
            <p v-else class="aw-group-empty">还没有对话</p>
          </section>

          <p v-if="!employees.length && !loadingEmployees" class="aw-zone-empty">还没有数字员工</p>
          <p v-else-if="employees.length && !employeeGroups.length" class="aw-zone-empty">无匹配结果</p>
        </div>
      </div>

      <!-- 次级入口 -->
      <nav class="aw-nav">
        <router-link to="/agents" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/agents' }">
          <AppIcon name="users" :size="15" /><span>员工名册</span>
        </router-link>
        <router-link to="/graphclaw?tab=tasks" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/graphclaw' && route.query.tab === 'tasks' }">
          <AppIcon name="clock" :size="15" /><span>定时任务</span>
        </router-link>
        <router-link to="/graphclaw?tab=skills" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/graphclaw' && route.query.tab === 'skills' }">
          <AppIcon name="plug" :size="15" /><span>技能连接器</span>
        </router-link>
        <router-link to="/memory" class="aw-nav-item" :class="{ 'aw-nav-on': route.path === '/memory' }">
          <AppIcon name="layers" :size="15" /><span>记忆</span>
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
      <router-view v-if="!showChat" />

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
        <!-- 顶栏：当前数字员工（与侧栏同款首字色块） -->
        <header class="aw-top">
          <div class="aw-top-emp">
            <span class="aw-emp-avatar">{{ (currentEmployee?.name || 'H').slice(0, 1) }}</span>
            <b class="aw-top-name">{{ currentEmployee?.name || '数字员工' }}</b>
          </div>
          <div class="aw-top-acts">
            <button class="aw-top-new" @click="newChat">
              <AppIcon name="plus" :size="13" /><span>新对话</span>
            </button>
          </div>
        </header>

        <!-- 消息区 -->
        <div ref="scrollEl" class="aw-scroll">
          <!-- 空态：我是谁 + 能干什么 + 试试这样开始 -->
          <div v-if="!chat.messages.length" class="aw-empty">
            <div class="aw-empty-avatar">{{ (currentEmployee?.name || 'H').slice(0, 1) }}</div>
            <h1 class="aw-empty-title">{{ currentEmployee?.name || '数字员工' }}</h1>
            <p class="aw-empty-sub">{{ currentEmployee?.desc || '通用数字员工，随时待命' }}</p>

            <p class="aw-empty-label">可以这样开始</p>
            <div class="aw-suggests">
              <button v-for="q in suggestions" :key="q" class="aw-suggest" @click="sendSuggestion(q)">{{ q }}</button>
            </div>
          </div>

          <!-- 对话流 -->
          <div v-else class="aw-thread">
            <ChatMessage v-for="(m, i) in chat.messages" :key="i" :message="m" />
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
/* 侧栏逐项对齐 WorkBuddy（.wb-sidebar）：232px / bg-secondary / 右描边 */
.aw-side {
  width: 232px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px 10px;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border);
  overflow: hidden;
}

.aw-brand {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 6px 4px;
  text-decoration: none;
}
.aw-brand-badge {
  width: 30px; height: 30px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  background: var(--brand-grad);
  box-shadow: 0 2px 6px rgba(67, 83, 232, 0.28);
  color: #fff; font-weight: 700; font-size: 15px;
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

/* 新建对话：WorkBuddy 的 .wb-newchat/.wb-nav-btn 同款——文字按钮 + hover 灰底 */
.aw-new {
  display: flex; align-items: center; gap: 8px;
  padding: 8px 10px;
  border: none; border-radius: 8px;
  background: transparent; color: var(--text);
  font-size: 13.5px; font-weight: 600; font-family: inherit;
  cursor: pointer;
  transition: background-color .12s;
}
.aw-new svg { width: 15px; height: 15px; color: var(--text-secondary); }
.aw-new:hover { background: var(--accent-soft); color: var(--nav-active); }

.aw-zone { display: flex; flex-direction: column; min-height: 0; }
.aw-zone-grow { flex: 1; }
/* 分区标题 = .wb-zone-title 原样：11px/600/uppercase/0.08em */
.aw-zone-head {
  display: flex; align-items: center; justify-content: space-between;
  margin: 4px 8px 4px;
  padding: 0;
  font-size: 11px; font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-muted);
}
.aw-zone-act {
  display: flex; align-items: center; justify-content: center;
  border: none; background: none; cursor: pointer;
  color: var(--text-muted); font-size: 14px; line-height: 1;
  padding: 2px 3px; border-radius: 4px;
}
.aw-zone-act:hover { color: var(--text); background: var(--bg-tertiary); }

.aw-zone-empty {
  margin: 0; padding: 10px 8px;
  font-size: 12px; color: var(--text-muted);
}

/* ── 员工 → 会话 分组 ── */
.aw-groups {
  flex: 1; min-height: 0;
  overflow-y: auto; overflow-x: hidden;
  display: flex; flex-direction: column; gap: 3px;
  min-width: 0;
}
/* 一个员工 = 一张分组卡：头行 + 其会话。
   层级：员工行浅靛蓝（当前员工）→ 会话行更深一档（当前会话），
   不做「容器染色 + 内容白底」那种反色，浅色主题下会显得头重脚轻。 */
.aw-group {
  border-radius: 10px;
  padding: 3px;
  transition: background-color .12s;
}
.aw-group-on .aw-group-head { background: var(--accent-soft); }

.aw-group-head {
  width: 100%;
  display: flex; align-items: center; gap: 9px;
  padding: 6px 7px;
  border: none; border-radius: 8px;
  background: none; cursor: pointer; text-align: left;
  font-family: inherit;
  transition: background-color .12s;
}
.aw-group-head:hover { background: var(--accent-soft-strong); }

/* 头像 26px 首字块 + 右下角在岗绿点（同参考图） */
.aw-group-avatar {
  position: relative;
  width: 26px; height: 26px; border-radius: 8px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 12px; font-weight: 600;
  background: linear-gradient(135deg, #97a0cf, #5b6494);
}
/* 定制化员工不在这里（员工名册 / 法律助手），侧栏只剩数字员工的灰蓝头像 */
.aw-online {
  position: absolute; right: -3px; bottom: -3px;
  width: 9px; height: 9px; border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 0 2px var(--bg-secondary);
}

.aw-group-meta {
  display: flex; flex-direction: column; gap: 1px;
  flex: 1; min-width: 0;
}
.aw-group-name {
  display: flex; align-items: center; gap: 4px;
  font-size: 12.5px; font-weight: 500; color: var(--text);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.aw-group-desc {
  font-style: normal;
  font-size: 11px; color: var(--text-muted);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

.aw-group-sess {
  display: flex; flex-direction: column; gap: 1px;
  padding: 1px 0 2px 6px;
  min-width: 0;
}
.aw-group-empty {
  margin: 0; padding: 2px 8px 6px 40px;
  font-size: 11.5px; color: var(--text-muted);
}

/* 会话项：图标 + 标题 + 时间；hover 变色，当前会话上白底 + 左侧主色条 */
.aw-sess {
  position: relative;
  width: 100%;
  display: flex; align-items: center; gap: 7px;
  padding: 6px 8px;
  border: none; border-radius: 7px;
  background: none; cursor: pointer; text-align: left;
  font-family: inherit;
  transition: background-color .12s;
}
.aw-sess:hover { background: var(--accent-soft); }
/* 当前会话：和员工行同色系但深一档 + 左侧主色条，不用白底 */
.aw-sess.aw-sess-on {
  background: var(--accent-soft-strong);
  box-shadow: inset 2px 0 0 var(--primary);
}
.aw-sess-ico { color: var(--text-muted); flex-shrink: 0; }
.aw-sess-on .aw-sess-ico { color: var(--primary); }

/* 「展开更多」：底部一行小字 + 箭头 */
.aw-group-more {
  display: flex; align-items: center; gap: 5px;
  width: 100%;
  padding: 5px 8px 5px 30px;
  border: none; border-radius: 7px;
  background: none; cursor: pointer;
  font-size: 11.5px; font-family: inherit; color: var(--text-muted);
  text-align: left;
}
.aw-group-more:hover { color: var(--nav-active); background: var(--accent-soft-strong); }
.aw-group-more-arrow { transition: transform .12s; line-height: 1; }
.aw-flip { transform: rotate(180deg); }
.aw-sess-title {
  flex: 1; min-width: 0;
  font-size: 12.5px; color: var(--text-secondary);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.aw-sess-on .aw-sess-title { color: var(--nav-active); font-weight: 500; }
.aw-sess-time { font-size: 10px; color: var(--text-muted); flex-shrink: 0; }
.aw-sess-del {
  position: absolute; right: 6px; top: 50%; transform: translateY(-50%);
  display: flex; align-items: center; justify-content: center;
  width: 18px; height: 18px;
  border-radius: 5px; color: var(--text-muted);
  background: var(--bg-secondary); opacity: 0;
}
.aw-sess:hover .aw-sess-del { opacity: 1; }
.aw-sess-del:hover { color: #ef4444; }
.aw-sess:hover .aw-sess-time { opacity: 0; }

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

.aw-top {
  display: flex; align-items: center; justify-content: space-between;
  gap: 12px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--border);
}
.aw-top-emp { display: flex; align-items: center; gap: 8px; min-width: 0; }
.aw-top-name { font-size: 13px; color: var(--text); font-weight: 600; }
.aw-top-acts { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.aw-top-new {
  flex-shrink: 0;
  display: flex; align-items: center; gap: 5px;
  padding: 6px 12px; border-radius: 8px;
  border: 1px solid var(--border-strong); background: var(--bg);
  color: var(--text-secondary); font-size: 12px; font-family: inherit;
  cursor: pointer;
  transition: color .12s, background-color .12s, border-color .12s;
}
.aw-top-new:hover { color: var(--text); border-color: var(--text-muted); }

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
  height: 100%;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; padding: 40px 20px; gap: 6px;
}
/* 空态 = 侧栏头像放大版（渐变首字块）+ serif 标题（WorkBuddy 主区标题同款字体） */
.aw-empty-avatar {
  width: 46px; height: 46px; border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 18px; font-weight: 700;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
}
.aw-empty-title {
  margin: 14px 0 0;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 21px; font-weight: 700; color: var(--text);
}
/* 副标题用 68% 黑（不是 42% 的灰），13px/1.7：和标题拉开层级但不发虚 */
.aw-empty-sub {
  margin: 8px 0 0;
  max-width: 480px;
  font-size: 13.5px; line-height: 1.65;
  color: var(--text-secondary);
}
.aw-empty-label {
  margin: 26px 0 10px;
  font-size: 12px; font-weight: 500; letter-spacing: .01em;
  color: var(--text-secondary);
}
.aw-suggests { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; max-width: 660px; }
/* 建议项：浅灰底 + 一档更深的描边（纯白底+浅描边在浅色主题里等于没画框），hover 上浅靛蓝 */
.aw-suggest {
  padding: 8px 14px; border-radius: 9px;
  border: 1px solid var(--border-strong); background: var(--bg-secondary);
  color: var(--text-secondary); font-size: 13px; font-family: inherit;
  cursor: pointer; transition: background-color .12s, color .12s, border-color .12s;
}
.aw-suggest:hover {
  color: var(--nav-active);
  background: var(--accent-soft);
  border-color: var(--accent-ring);
}

.aw-thread { max-width: 860px; margin: 0 auto; padding-bottom: 12px; }

.aw-continue { display: flex; justify-content: center; padding: 6px 0; }
.aw-continue button {
  display: flex; align-items: center; gap: 6px;
  padding: 7px 14px; border-radius: 999px; border: none;
  background: var(--primary); color: #fff;
  font-size: 12px; font-family: inherit; cursor: pointer;
}

/* ── 搜索 / 溢出入口 ── */
.aw-zone-tools { display: flex; align-items: center; gap: 2px; }

/* 搜索框走"轻描边"：侧栏里不出现白色填充块，避免和卡片抢视觉 */
.aw-emp-search { position: relative; padding: 0 4px 6px; }
.aw-emp-search input {
  width: 100%;
  padding: 4px 20px 4px 2px;
  border: none; border-bottom: 1px solid var(--border); border-radius: 0;
  background: transparent; color: var(--text);
  font-size: 12px; font-family: inherit; outline: none;
  box-sizing: border-box;
}
/* 放大镜贴右侧：左侧留给输入，不占位 */
.aw-search-ico {
  position: absolute;
  right: 6px; top: 6px;
  color: var(--text-muted);
  pointer-events: none;
}
.aw-emp-search input::placeholder { color: var(--text-muted); }
/* 聚焦时整条搜索框上浅靛蓝底：点进去能看出"现在在这里输入" */
.aw-emp-search input:focus {
  border-bottom-color: var(--primary);
  background: var(--accent-soft);
  border-radius: 6px;
}

.aw-emp-pin { font-style: normal; font-size: 9px; color: var(--text-muted); }

@media (max-width: 860px) {
  .aw-side { width: 208px; }
}
</style>
