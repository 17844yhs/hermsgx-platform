<script setup>
// 记忆中心：以「我」为主体，看不同员工分别记住了什么
// - 员工记忆：每个员工各存一份（互不可见），可增可删
// - 短期记忆：某段会话的工作记忆（最近轮次 + 摘要 + 案情简报），只读
// - 租户记忆：当前登录账号级别，跨员工共享
import { computed, onMounted, ref, watch } from 'vue'

import { useChatStore } from '../stores/chat'
import { getDigitalEmployees } from '../api/employees'
import { getSessions } from '../api/chat'
import { avatarSrc, LEGAL_AVATAR } from '../constants/avatars'
import {
  listEmployeeMemoryGroups,
  addEmployeeMemory,
  updateEmployeeMemory,
  deleteEmployeeMemory,
  listTenantMemories,
  addTenantMemory,
  updateTenantMemory,
  deleteTenantMemory,
  getShortTermMemory,
} from '../api/memory'
import AppIcon from '../components/AppIcon.vue'

const chat = useChatStore()

const TAB_EMP = 'emp'
const TAB_SHORT = 'short'
const TAB_TENANT = 'tenant'

const tab = ref(TAB_EMP)
const error = ref('')

const MAX_COUNT = 20

// ── 员工记忆 ──
const employees = ref([])
const groups = ref([])          // [{ employee_id, items: [] }]
const empLoading = ref(false)
const addingFor = ref(null)     // 正在添加的员工 id
const draft = ref('')
const draftTag = ref('背景')
const saving = ref(false)
const EMP_TAGS = ['背景', '偏好', '案件']

// 搜索 + 标签筛选（对齐 ChatGPT Memory / Claude Projects 的记忆管理）
const empKeyword = ref('')
const empTagFilter = ref('')

function hitItem(item, keyword, tag) {
  if (tag && item.tag !== tag) return false
  const q = keyword.trim().toLowerCase()
  if (!q) return true
  return `${item.content || ''} ${item.tag || ''}`.toLowerCase().includes(q)
}

const empFiltering = computed(() => !!(empKeyword.value.trim() || empTagFilter.value))

const filteredGroups = computed(() =>
  groups.value
    .map((g) => ({
      ...g,
      items: g.items.filter((i) => hitItem(i, empKeyword.value, empTagFilter.value)),
    }))
    .filter((g) => (empFiltering.value ? g.items.length > 0 : true))
)

function empCount(employeeId) {
  return groups.value.find((g) => g.employee_id === employeeId)?.items.length || 0
}

function resetEmpFilters() {
  empKeyword.value = ''
  empTagFilter.value = ''
}

// ── 编辑记忆（员工记忆 / 租户记忆共用一套编辑态）──
const editing = ref(null) // { scope: 'emp' | 'tenant', employeeId, key }
const editContent = ref('')
const editTag = ref('背景')
const editSaving = ref(false)

function isEditing(scope, employeeId, key) {
  const e = editing.value
  if (!e || e.scope !== scope || e.key !== key) return false
  return scope === 'tenant' || e.employeeId === employeeId
}

function startEdit(scope, employeeId, item) {
  editing.value = { scope, employeeId, key: item.key }
  editContent.value = item.content || ''
  editTag.value = item.tag || (scope === 'tenant' ? TENANT_TAGS[0] : EMP_TAGS[0])
  error.value = ''
}

function cancelEdit() {
  editing.value = null
  editContent.value = ''
}

async function saveEdit() {
  const cur = editing.value
  const content = editContent.value.trim()
  if (!cur || !content || editSaving.value) return
  editSaving.value = true
  error.value = ''
  try {
    if (cur.scope === 'emp') {
      const updated = await updateEmployeeMemory(cur.employeeId, cur.key, { content, tag: editTag.value })
      const g = groups.value.find((x) => x.employee_id === cur.employeeId)
      if (g) g.items = g.items.map((i) => (i.key === cur.key ? { ...i, ...updated } : i))
    } else {
      const updated = await updateTenantMemory(cur.key, { content, tag: editTag.value })
      tenantItems.value = tenantItems.value.map((i) => (i.key === cur.key ? { ...i, ...updated } : i))
    }
    editing.value = null
  } catch (e) {
    error.value = e.app_message || e.response?.data?.detail || '保存失败，请重试'
  } finally {
    editSaving.value = false
  }
}

// ── 租户记忆 ──
const tenantItems = ref([])
const tenantLoading = ref(false)
const tenantContent = ref('')
const tenantTag = ref('通用')
const tenantSubmitting = ref(false)
const TENANT_TAGS = ['通用', '身份', '偏好']
const tenantKeyword = ref('')
const tenantTagFilter = ref('')
const tenantFiltering = computed(() => !!(tenantKeyword.value.trim() || tenantTagFilter.value))
const filteredTenant = computed(() =>
  tenantItems.value.filter((i) => hitItem(i, tenantKeyword.value, tenantTagFilter.value))
)
function resetTenantFilters() {
  tenantKeyword.value = ''
  tenantTagFilter.value = ''
}

// ── 短期记忆 ──
const sessions = ref([])
const sessionId = ref(null)
const shortTerm = ref(null)
const shortLoading = ref(false)

const empTotal = computed(() =>
  groups.value.reduce((n, g) => n + g.items.length, 0)
)

const tabs = computed(() => [
  { key: TAB_EMP, label: '员工记忆', count: empTotal.value },
  { key: TAB_SHORT, label: '短期记忆', count: shortTerm.value?.recent?.length || 0 },
  { key: TAB_TENANT, label: '租户记忆', count: tenantItems.value.length },
])

function nameOf(id) {
  if (id === 'legal') return '法律员工'
  return employees.value.find((e) => e.id === id)?.name || id
}

function emojiOf(id) {
  if (id === 'legal') return LEGAL_AVATAR
  return employees.value.find((e) => e.id === id)?.emoji || ''
}

async function loadEmployeeMemories() {
  empLoading.value = true
  error.value = ''
  try {
    employees.value = await getDigitalEmployees()
    const res = await listEmployeeMemoryGroups(employees.value.map((e) => e.id))
    groups.value = res.data.groups
  } catch (e) {
    error.value = e.app_message || '员工记忆加载失败'
  } finally {
    empLoading.value = false
  }
}

async function saveEmployeeMemory(group) {
  const text = draft.value.trim()
  if (!text || saving.value) return
  saving.value = true
  error.value = ''
  try {
    await addEmployeeMemory(group.employee_id, text, draftTag.value)
    draft.value = ''
    addingFor.value = null
    await refreshGroup(group.employee_id)
  } catch (e) {
    error.value = e.app_message || e.response?.data?.detail || '保存失败'
  } finally {
    saving.value = false
  }
}

async function refreshGroup(employeeId) {
  try {
    const res = await listEmployeeMemoryGroups([employeeId])
    const next = res.data.groups[0]
    const i = groups.value.findIndex((g) => g.employee_id === employeeId)
    if (i >= 0) groups.value[i] = next
  } catch {
    /* 单组刷新失败不影响其余分组 */
  }
}

async function removeEmployeeMemory(employeeId, key) {
  error.value = ''
  try {
    await deleteEmployeeMemory(employeeId, key)
    if (editing.value?.scope === 'emp' && editing.value?.key === key) cancelEdit()
    await refreshGroup(employeeId)
  } catch (e) {
    error.value = e.app_message || '删除失败'
  }
}

// ── 租户记忆 ──
async function loadTenant() {
  tenantLoading.value = true
  try {
    const res = await listTenantMemories()
    tenantItems.value = res.data.items
  } catch (e) {
    error.value = e.app_message || '租户记忆加载失败'
  } finally {
    tenantLoading.value = false
  }
}

async function submitTenant() {
  const text = tenantContent.value.trim()
  if (!text || tenantSubmitting.value) return
  tenantSubmitting.value = true
  error.value = ''
  try {
    await addTenantMemory(text, tenantTag.value)
    tenantContent.value = ''
    await loadTenant()
  } catch (e) {
    error.value = e.app_message || e.response?.data?.detail || '添加失败'
  } finally {
    tenantSubmitting.value = false
  }
}

async function removeTenant(key) {
  try {
    await deleteTenantMemory(key)
    if (editing.value?.scope === 'tenant' && editing.value?.key === key) cancelEdit()
    await loadTenant()
  } catch (e) {
    error.value = e.app_message || '删除失败'
  }
}

// ── 短期记忆 ──
async function loadSessions() {
  try {
    const all = await getSessions()
    const ids = new Set(employees.value.map((e) => e.id))
    sessions.value = all.filter((s) => ids.has(s.employee_id))
    const cur = chat.currentSessionId
    sessionId.value = sessions.value.some((s) => s.session_id === cur)
      ? cur
      : sessions.value[0]?.session_id || null
  } catch {
    sessions.value = []
  }
}

async function loadShort() {
  shortLoading.value = true
  error.value = ''
  try {
    const res = await getShortTermMemory(sessionId.value)
    shortTerm.value = res.data
    sessionId.value = res.data.session_id || sessionId.value
  } catch (e) {
    error.value = e.app_message || '短期记忆加载失败'
  } finally {
    shortLoading.value = false
  }
}

function day(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getMonth() + 1}/${d.getDate()}`
}

watch(tab, (v) => {
  if (v === TAB_SHORT && !shortTerm.value) loadShort()
})

watch(sessionId, (v, old) => {
  if (v && v !== old && tab.value === TAB_SHORT && shortTerm.value) loadShort()
})

onMounted(async () => {
  await loadEmployeeMemories()
  loadTenant()
  loadSessions()
})
</script>

<template>
  <div class="mc-page">
    <header class="mc-head">
      <h1 class="mc-title">记忆</h1>
      <p class="mc-sub">
        你的记忆按员工分开：工作台每个数字员工各记一份关于你的事；租户记忆属于当前登录账号，跨员工共享。
      </p>
    </header>

    <nav class="mc-tabs">
      <button
        v-for="t in tabs"
        :key="t.key"
        class="mc-tab"
        :class="{ 'mc-tab-on': tab === t.key }"
        @click="tab = t.key"
      >
        {{ t.label }}
        <em class="mc-tab-count">{{ t.count }}</em>
      </button>
    </nav>

    <p v-if="error" class="mc-error">{{ error }}</p>

    <!-- ── 员工记忆 ── -->
    <section v-if="tab === TAB_EMP" class="mc-panel">
      <p class="mc-note">
        每个员工只记得你告诉它的那部分——不同员工的记忆互不可见。记忆由你手动维护，对话时按员工自动注入。
      </p>

      <div class="mc-filters">
        <div class="mc-search">
          <AppIcon name="search" :size="13" />
          <input v-model="empKeyword" placeholder="搜索记忆内容或标签…" autocomplete="off" />
          <button v-if="empKeyword" type="button" class="mc-search-clear" title="清空" @click="empKeyword = ''">
            <AppIcon name="x" :size="11" />
          </button>
        </div>
        <div class="mc-tag-filters">
          <button type="button" class="mc-filter-chip" :class="{ on: !empTagFilter }" @click="empTagFilter = ''">全部</button>
          <button
            v-for="t in EMP_TAGS"
            :key="t"
            type="button"
            class="mc-filter-chip"
            :class="{ on: empTagFilter === t }"
            @click="empTagFilter = empTagFilter === t ? '' : t"
          >{{ t }}</button>
        </div>
      </div>

      <p v-if="empLoading" class="mc-empty">加载中…</p>
      <div v-else class="mc-groups">
        <article v-for="g in filteredGroups" :key="g.employee_id" class="mc-group">
          <header class="mc-group-head">
            <span
              class="mc-group-avatar"
              :class="{ 'mc-group-avatar-legal': g.employee_id === 'legal', 'mc-group-avatar-img': !!avatarSrc(emojiOf(g.employee_id)) }"
            >
              <img v-if="avatarSrc(emojiOf(g.employee_id))" :src="avatarSrc(emojiOf(g.employee_id))" alt="" />
              <template v-else>{{ emojiOf(g.employee_id) || (nameOf(g.employee_id) || '?').slice(0, 1) }}</template>
            </span>
            <div class="mc-group-meta">
              <b class="mc-group-name">{{ nameOf(g.employee_id) }}</b>
              <span class="mc-group-count">{{ empCount(g.employee_id) }} / {{ MAX_COUNT }} 条记忆</span>
            </div>
            <button
              class="mc-group-add"
              @click="addingFor = addingFor === g.employee_id ? null : g.employee_id; draft = ''"
            >
              {{ addingFor === g.employee_id ? '收起' : '＋ 添加' }}
            </button>
          </header>

          <ul v-if="g.items.length" class="mc-list">
            <li
              v-for="item in g.items"
              :key="item.key"
              class="mc-item"
              :class="{ 'mc-item-editing': isEditing('emp', g.employee_id, item.key) }"
            >
              <div v-if="isEditing('emp', g.employee_id, item.key)" class="mc-edit">
                <div class="mc-tags">
                  <button
                    v-for="t in EMP_TAGS"
                    :key="t"
                    type="button"
                    class="mc-tag"
                    :class="{ 'mc-tag-on': editTag === t }"
                    @click="editTag = t"
                  >{{ t }}</button>
                </div>
                <textarea v-model="editContent" rows="2" maxlength="500" class="mc-input"></textarea>
                <div class="mc-form-foot">
                  <span class="mc-count">{{ editContent.length }}/500</span>
                  <div class="mc-edit-acts">
                    <button type="button" class="mc-cancel" :disabled="editSaving" @click="cancelEdit">取消</button>
                    <button
                      type="button"
                      class="mc-add"
                      :disabled="editSaving || !editContent.trim()"
                      @click="saveEdit"
                    >{{ editSaving ? '保存中…' : '保存' }}</button>
                  </div>
                </div>
              </div>
              <template v-else>
                <div class="mc-item-main">
                  <span class="mc-item-tag">{{ item.tag }}</span>
                  <p class="mc-item-text">{{ item.content }}</p>
                </div>
                <div class="mc-item-side">
                  <span class="mc-item-meta">{{ day(item.created_at) }}</span>
                  <div class="mc-item-acts">
                    <button type="button" class="mc-edit-btn" @click="startEdit('emp', g.employee_id, item)">编辑</button>
                    <button type="button" class="mc-del" @click="removeEmployeeMemory(g.employee_id, item.key)">删除</button>
                  </div>
                </div>
              </template>
            </li>
          </ul>
          <p v-else-if="!empFiltering" class="mc-empty mc-empty-inline">这个员工还没有记住关于你的事。</p>
          <p v-else class="mc-empty mc-empty-inline">当前筛选条件下没有匹配的记忆。</p>

          <div v-if="addingFor === g.employee_id" class="mc-add-row">
            <div class="mc-tags">
              <button
                v-for="t in EMP_TAGS"
                :key="t"
                class="mc-tag"
                :class="{ 'mc-tag-on': draftTag === t }"
                @click="draftTag = t"
              >{{ t }}</button>
            </div>
            <textarea
              v-model="draft"
              rows="2"
              maxlength="500"
              :placeholder="`写下希望${nameOf(g.employee_id)}记住的事`"
              class="mc-input"
            ></textarea>
            <div class="mc-form-foot">
              <span class="mc-count">{{ draft.length }}/500</span>
              <button
                class="mc-add"
                :disabled="saving || !draft.trim() || empCount(g.employee_id) >= MAX_COUNT"
                @click="saveEmployeeMemory(g)"
              >{{ saving ? '保存中…' : '保存' }}</button>
            </div>
          </div>
        </article>
      </div>
      <p v-if="!empLoading && !groups.length" class="mc-empty">还没有数字员工，去工作台新建一个后再来配置记忆。</p>
      <p v-if="!empLoading && empFiltering && !filteredGroups.length && groups.length" class="mc-empty">
        没有匹配当前条件的记忆。
        <button type="button" class="mc-reset" @click="resetEmpFilters">清除筛选</button>
      </p>
    </section>

    <!-- ── 短期记忆 ── -->
    <section v-else-if="tab === TAB_SHORT" class="mc-panel">
      <p class="mc-note">
        这段对话的近期消息（只读）。短期记忆随会话产生、随会话消失，不写入员工记忆。
      </p>

      <div class="mc-session-row">
        <label class="mc-session-label" for="mc-session">会话</label>
        <select id="mc-session" v-model="sessionId" class="mc-select">
          <option v-if="!sessions.length" :value="null">最近一个会话</option>
          <option v-for="s in sessions" :key="s.session_id" :value="s.session_id">
            {{ nameOf(s.employee_id) }} · {{ s.title }}
          </option>
        </select>
      </div>

      <p v-if="shortLoading" class="mc-empty">加载中…</p>
      <template v-else-if="shortTerm && shortTerm.session_id">
        <div v-if="shortTerm.summary || shortTerm.case_brief" class="mc-blocks">
          <div class="mc-block">
            <span class="mc-block-label">滚动摘要</span>
            <p class="mc-block-text">{{ shortTerm.summary || '（尚未触发摘要——历史还没超出预算）' }}</p>
          </div>
          <div class="mc-block">
            <span class="mc-block-label">案情简报</span>
            <p class="mc-block-text">{{ shortTerm.case_brief || '（本次会话还没有结构化抽取的事实）' }}</p>
          </div>
        </div>

        <div class="mc-block mc-block-wide">
          <span class="mc-block-label">
            最近轮次
            <em v-if="shortTerm.pending" class="mc-pending">· 图停在待恢复处</em>
          </span>
          <ul v-if="shortTerm.recent.length" class="mc-turns">
            <li v-for="(m, i) in shortTerm.recent" :key="i" class="mc-turn">
              <span class="mc-turn-role" :class="{ 'mc-turn-role-user': m.role === 'user' }">
                {{ m.role === 'user' ? '你' : '助手' }}
              </span>
              <p class="mc-turn-text">{{ m.content }}</p>
            </li>
          </ul>
          <p v-else class="mc-block-text">（这个会话还没有消息）</p>
        </div>
      </template>
      <p v-else class="mc-empty">还没有会话。发起一次对话后，这里会显示它的短期记忆。</p>
    </section>

    <!-- ── 租户记忆 ── -->
    <section v-else class="mc-panel">
      <p class="mc-note">
        当前登录账号的记忆，跨员工共享——身份、称呼、常用口径这类不必反复交代的事写在这里。
      </p>

      <div class="mc-filters">
        <div class="mc-search">
          <AppIcon name="search" :size="13" />
          <input v-model="tenantKeyword" placeholder="搜索租户记忆…" autocomplete="off" />
          <button v-if="tenantKeyword" type="button" class="mc-search-clear" title="清空" @click="tenantKeyword = ''">
            <AppIcon name="x" :size="11" />
          </button>
        </div>
        <div class="mc-tag-filters">
          <button type="button" class="mc-filter-chip" :class="{ on: !tenantTagFilter }" @click="tenantTagFilter = ''">全部</button>
          <button
            v-for="t in TENANT_TAGS"
            :key="t"
            type="button"
            class="mc-filter-chip"
            :class="{ on: tenantTagFilter === t }"
            @click="tenantTagFilter = tenantTagFilter === t ? '' : t"
          >{{ t }}</button>
        </div>
      </div>

      <div class="mc-form">
        <div class="mc-tags">
          <button
            v-for="t in TENANT_TAGS"
            :key="t"
            class="mc-tag"
            :class="{ 'mc-tag-on': tenantTag === t }"
            @click="tenantTag = t"
          >{{ t }}</button>
        </div>
        <textarea
          v-model="tenantContent"
          rows="3"
          maxlength="500"
          placeholder="例如：本人姓陈，习惯先看结论再看依据，答复里请注明法条出处"
          class="mc-input"
        ></textarea>
        <div class="mc-form-foot">
          <span class="mc-count">{{ tenantContent.length }}/500 · 已存 {{ tenantItems.length }}/{{ MAX_COUNT }}</span>
          <button
            class="mc-add"
            :disabled="tenantSubmitting || !tenantContent.trim() || tenantItems.length >= MAX_COUNT"
            @click="submitTenant"
          >{{ tenantSubmitting ? '保存中…' : '添加' }}</button>
        </div>
      </div>

      <p v-if="tenantLoading" class="mc-empty">加载中…</p>
      <p v-else-if="!tenantItems.length" class="mc-empty">账号还没有租户记忆。</p>
      <p v-else-if="tenantFiltering && !filteredTenant.length" class="mc-empty">
        没有匹配当前条件的记忆。
        <button type="button" class="mc-reset" @click="resetTenantFilters">清除筛选</button>
      </p>
      <ul v-else class="mc-list">
        <li
          v-for="item in filteredTenant"
          :key="item.key"
          class="mc-item"
          :class="{ 'mc-item-editing': isEditing('tenant', null, item.key) }"
        >
          <div v-if="isEditing('tenant', null, item.key)" class="mc-edit">
            <div class="mc-tags">
              <button
                v-for="t in TENANT_TAGS"
                :key="t"
                type="button"
                class="mc-tag"
                :class="{ 'mc-tag-on': editTag === t }"
                @click="editTag = t"
              >{{ t }}</button>
            </div>
            <textarea v-model="editContent" rows="2" maxlength="500" class="mc-input"></textarea>
            <div class="mc-form-foot">
              <span class="mc-count">{{ editContent.length }}/500</span>
              <div class="mc-edit-acts">
                <button type="button" class="mc-cancel" :disabled="editSaving" @click="cancelEdit">取消</button>
                <button
                  type="button"
                  class="mc-add"
                  :disabled="editSaving || !editContent.trim()"
                  @click="saveEdit"
                >{{ editSaving ? '保存中…' : '保存' }}</button>
              </div>
            </div>
          </div>
          <template v-else>
            <div class="mc-item-main">
              <span class="mc-item-tag">{{ item.tag }}</span>
              <p class="mc-item-text">{{ item.content }}</p>
            </div>
            <div class="mc-item-side">
              <span class="mc-item-meta">{{ item.created_by || '成员' }} · {{ day(item.created_at) }}<em v-if="item.updated_at" title="编辑过"> · 已编辑</em></span>
              <div class="mc-item-acts">
                <button type="button" class="mc-edit-btn" @click="startEdit('tenant', null, item)">编辑</button>
                <button type="button" class="mc-del" @click="removeTenant(item.key)">删除</button>
              </div>
            </div>
          </template>
        </li>
      </ul>
      <p v-if="tenantItems.length >= MAX_COUNT" class="mc-empty">
        已达 {{ MAX_COUNT }} 条上限，删除部分条目后才能继续添加。
      </p>
    </section>
  </div>
</template>

<style scoped>
.mc-page {
  max-width: 780px;
  margin: 0 auto;
  padding: 26px 24px 40px;
}

.mc-head { margin-bottom: 16px; }
.mc-title {
  margin: 0;
  font-size: 19px;
  font-weight: 600;
  color: var(--text);
}
.mc-sub {
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-secondary);
}

/* 分区切换：下划线式，不做胶囊 */
.mc-tabs {
  display: flex;
  gap: 18px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 16px;
}
.mc-tab {
  position: relative;
  padding: 0 0 9px;
  border: none;
  background: none;
  font-size: 13px;
  font-family: inherit;
  color: var(--text-muted);
  cursor: pointer;
  transition: color .12s;
}
.mc-tab:hover { color: var(--text-secondary); }
.mc-tab-on { color: var(--nav-active); font-weight: 500; }
.mc-tab-on::after {
  content: '';
  position: absolute;
  left: 0; right: 0; bottom: -1px;
  height: 2px;
  border-radius: 2px;
  background: var(--primary);
}
.mc-tab-count {
  font-style: normal;
  margin-left: 4px;
  font-size: 11px;
  color: var(--text-muted);
}

.mc-error {
  margin: 0 0 12px;
  font-size: 12.5px;
  color: #dc2626;
}

.mc-note {
  margin: 0 0 14px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-secondary);
}

.mc-empty {
  margin: 10px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-muted);
}
.mc-empty-inline { margin: 4px 0 0; padding-left: 2px; }

/* ── 员工分组卡 ── */
.mc-groups {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.mc-group {
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  padding: 12px 14px 12px;
}
.mc-group-head {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 8px;
}
.mc-group-avatar {
  width: 26px; height: 26px; border-radius: 8px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 12px; font-weight: 600;
  background: linear-gradient(135deg, #97a0cf, #5b6494);
  overflow: hidden;
}
.mc-group-avatar.mc-group-avatar-img { background: none; }
.mc-group-avatar img {
  width: 100%; height: 100%; border-radius: 50%;
  object-fit: cover; display: block;
}
.mc-group-avatar-legal { background: var(--brand-grad); }
.mc-group-avatar-legal.mc-group-avatar-img { background: none; }
.mc-group-meta {
  display: flex; align-items: baseline; gap: 8px;
  flex: 1; min-width: 0;
}
.mc-group-name {
  font-size: 13px; font-weight: 600; color: var(--text);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.mc-group-count { font-size: 11.5px; color: var(--text-muted); }
.mc-group-add {
  flex-shrink: 0;
  padding: 3px 8px;
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  background: var(--bg);
  color: var(--text-secondary);
  font-size: 11.5px;
  font-family: inherit;
  cursor: pointer;
}
.mc-group-add:hover { color: var(--nav-active); border-color: var(--accent-ring); background: var(--accent-soft); }

/* ── 条目列表 ── */
.mc-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mc-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 11px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--bg-secondary);
}
.mc-item-main { min-width: 0; }
.mc-item-tag {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--bg);
  color: var(--text-muted);
}
.mc-item-text {
  margin: 5px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}
.mc-item-side {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.mc-item-meta { font-size: 11px; color: var(--text-muted); }
.mc-del {
  border: none;
  background: none;
  padding: 0;
  font-size: 11.5px;
  font-family: inherit;
  color: var(--text-muted);
  cursor: pointer;
}
.mc-del:hover { color: #dc2626; }

/* ── 组内添加 ── */
.mc-add-row {
  margin-top: 10px;
  padding: 10px;
  border: 1px solid var(--border-strong);
  border-radius: 9px;
  background: var(--bg-secondary);
}

/* ── 短期记忆 ── */
.mc-session-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}
.mc-session-label { font-size: 12px; color: var(--text-muted); }
.mc-select {
  max-width: 420px;
  padding: 5px 8px;
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  background: var(--bg);
  color: var(--text);
  font-size: 12.5px;
  font-family: inherit;
  outline: none;
}

.mc-blocks {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-bottom: 8px;
}
.mc-block {
  padding: 11px 13px;
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  min-width: 0;
}
.mc-block-wide { margin-top: 8px; }
.mc-block-label {
  font-size: 11.5px;
  letter-spacing: .02em;
  color: var(--text-muted);
}
.mc-pending { font-style: normal; color: #b7791f; }
.mc-block-text {
  margin: 6px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

.mc-turns {
  list-style: none;
  margin: 8px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.mc-turn { display: flex; gap: 8px; align-items: flex-start; }
.mc-turn-role {
  flex-shrink: 0;
  width: 34px;
  font-size: 11px;
  line-height: 1.7;
  color: var(--text-muted);
}
.mc-turn-role-user { color: var(--text); }
.mc-turn-text {
  margin: 0;
  min-width: 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

/* ── 租户表单 ── */
.mc-form {
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 10px;
  margin-bottom: 14px;
}
.mc-tags { display: flex; gap: 6px; margin-bottom: 8px; }
.mc-tag {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--bg);
  font-size: 11.5px;
  font-family: inherit;
  color: var(--text-secondary);
  cursor: pointer;
}
.mc-tag:hover { color: var(--text); }
.mc-tag-on {
  border-color: transparent;
  background: var(--accent-soft-strong);
  color: var(--nav-active);
  font-weight: 500;
}
.mc-input {
  width: 100%;
  padding: 8px 9px;
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  background: var(--bg);
  color: var(--text);
  font-size: 13px;
  line-height: 1.6;
  font-family: inherit;
  resize: none;
  outline: none;
  box-sizing: border-box;
}
.mc-input::placeholder { color: var(--text-muted); }
.mc-input:focus { border-color: var(--accent-ring); box-shadow: 0 0 0 3px var(--accent-soft); }
.mc-form-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}
.mc-count { font-size: 11.5px; color: var(--text-muted); }
.mc-add {
  padding: 5px 14px;
  border: none;
  border-radius: 7px;
  background: var(--primary);
  color: #fff;
  font-size: 12.5px;
  font-family: inherit;
  cursor: pointer;
}
.mc-add:disabled { opacity: .45; cursor: not-allowed; }

/* ── 搜索 + 标签筛选 ── */
.mc-filters {
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: 10px;
  margin-bottom: 14px;
}
.mc-search {
  display: flex; align-items: center; gap: 7px;
  flex: 1; min-width: 200px; max-width: 320px;
  height: 34px; padding: 0 10px;
  border: 1px solid var(--border-strong); border-radius: 9px;
  background: var(--bg-secondary); color: var(--text-muted);
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.mc-search:focus-within {
  border-color: var(--primary-light); background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.mc-search input {
  flex: 1; min-width: 0; border: none; outline: none; background: transparent;
  color: var(--text); font-size: 12.5px; font-family: inherit;
}
.mc-search input::placeholder { color: var(--text-muted); }
.mc-search-clear {
  display: inline-flex; align-items: center; justify-content: center;
  padding: 2px; border: none; border-radius: 4px;
  background: transparent; color: var(--text-muted); cursor: pointer;
}
.mc-search-clear:hover { color: var(--text); background: var(--bg-tertiary); }
.mc-tag-filters { display: flex; flex-wrap: wrap; gap: 5px; }
.mc-filter-chip {
  height: 26px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 999px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 11.5px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.mc-filter-chip:hover { color: var(--text); border-color: var(--border-strong); }
.mc-filter-chip.on {
  color: var(--nav-active); border-color: var(--primary-light);
  background: var(--accent-soft); font-weight: 600;
}
.mc-reset {
  margin-left: 8px; border: none; background: none; padding: 0;
  color: var(--nav-active); font-size: 12.5px; font-family: inherit;
  cursor: pointer; text-decoration: underline;
}

/* ── 条目编辑态 ── */
.mc-item-editing {
  display: block;
  padding: 10px;
  border-color: var(--primary-light);
  background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.mc-edit { display: flex; flex-direction: column; gap: 2px; }
.mc-edit .mc-tags { margin-bottom: 6px; }
.mc-edit-acts { display: flex; align-items: center; gap: 8px; }
.mc-cancel {
  padding: 5px 12px;
  border: 1px solid var(--border-strong); border-radius: 7px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 12.5px; font-family: inherit; cursor: pointer;
}
.mc-cancel:hover:not(:disabled) { color: var(--text); border-color: var(--text-muted); }
.mc-cancel:disabled { opacity: .5; cursor: not-allowed; }
.mc-item-acts { display: flex; align-items: center; gap: 8px; }
.mc-edit-btn {
  border: none; background: none; padding: 0;
  font-size: 11.5px; font-family: inherit;
  color: var(--text-muted); cursor: pointer;
}
.mc-edit-btn:hover { color: var(--nav-active); }
.mc-item-meta em { font-style: normal; color: var(--text-muted); opacity: .8; }

@media (max-width: 640px) {
  .mc-page { padding: 20px 16px 32px; }
  .mc-blocks { grid-template-columns: 1fr; }
}
</style>
