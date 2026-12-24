<script setup>
// 数字员工库：数字员工多起来之后的「全部数字员工」视图（左栏只放常用几个）。
// 定制化员工（法律员工）不在这里，它们在员工名册 /agents。
// 交互参考 Dify 应用列表 / LobeChat 助手市场：搜索 + 分组 + 卡片网格 + 卡片操作。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useChatStore } from '../stores/chat'
import { getDigitalEmployees, deleteEmployee, duplicateEmployee } from '../api/employees'
import { avatarSrc } from '../constants/avatars'
import EmployeeCreateModal from '../components/EmployeeCreateModal.vue'
import AppIcon from '../components/AppIcon.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'

const router = useRouter()
const chat = useChatStore()

const employees = ref([])
const keyword = ref('')
const skillFilter = ref('')
const sortBy = ref('created')
const loading = ref(false)
const showCreate = ref(false)
const removed = ref('')
const notice = ref('')
let noticeTimer = null

function flash(text) {
  notice.value = text
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => { notice.value = '' }, 2800)
}

function match(e) {
  const k = keyword.value.trim().toLowerCase()
  if (!k) return true
  return [e.name, e.desc, ...(e.skills || [])].join(' ').toLowerCase().includes(k)
}

// 技能筛选：从当前员工已装配的技能里取去重后的标签
const allSkills = computed(() => {
  const set = new Set()
  for (const e of employees.value) for (const s of e.skills || []) set.add(s)
  return [...set]
})

const shown = computed(() => {
  let list = employees.value.filter(match)
  if (skillFilter.value) list = list.filter((e) => (e.skills || []).includes(skillFilter.value))
  if (sortBy.value === 'name') {
    return [...list].sort((a, b) => (a.name || '').localeCompare(b.name || '', 'zh-CN'))
  }
  return [...list].sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))
})
const total = computed(() => shown.value.length)

async function load() {
  loading.value = true
  try {
    // 只列数字员工：定制化员工在员工名册
    employees.value = await getDigitalEmployees()
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  keyword.value = ''
  skillFilter.value = ''
}

function enter(e) {
  router.push({ path: '/', query: { employee: e.id } })
}

function detail(e) {
  router.push({ name: 'EmployeeDetail', params: { employeeId: e.id } })
}

// 复制员工：直接生成一份「副本」，留在库里可继续改提示词
async function duplicate(e) {
  try {
    const copy = await duplicateEmployee(e, employees.value.map((x) => x.name))
    employees.value.push(copy)
    flash(`已复制为「${copy.name}」`)
  } catch (err) {
    flash(err?.response?.data?.detail || '复制失败，请稍后重试')
  }
}

// 删除员工同样走统一确认弹窗，不再用浏览器原生 confirm
const pendingDelete = ref(null)

function remove(e) {
  pendingDelete.value = e
}

async function confirmRemove() {
  const target = pendingDelete.value
  pendingDelete.value = null
  if (!target) return
  try {
    await deleteEmployee(target.id)
    employees.value = employees.value.filter((x) => x.id !== target.id)
    removed.value = target.name
    if (chat.currentEmployeeId === target.id) chat.currentEmployeeId = ''
    flash(`已删除「${target.name}」`)
  } catch {
    removed.value = ''
    flash('删除失败，请稍后重试')
  }
}

function onCreated(emp) {
  employees.value.push(emp)
  flash(`已创建「${emp.name}」`)
}

onMounted(load)
onBeforeUnmount(() => { if (noticeTimer) clearTimeout(noticeTimer) })
</script>

<template>
  <div class="lib">
    <header class="lib-head">
      <div>
        <h1>数字员工库</h1>
        <p>共 {{ employees.length }} 位数字员工，底座都是 Hermes，技能组合不同就是不同数字员工</p>
      </div>
      <button class="lib-new" @click="showCreate = true">
        <AppIcon name="plus" :size="13" /><span>新建数字员工</span>
      </button>
    </header>

    <div class="lib-bar">
      <div class="lib-search">
        <AppIcon name="search" :size="14" />
        <input v-model="keyword" placeholder="搜索数字员工名称、职责或技能" />
        <button v-if="keyword" class="lib-clear" title="清空" @click="keyword = ''">
          <AppIcon name="x" :size="12" />
        </button>
      </div>
      <label class="lib-sort">
        <span>排序</span>
        <select v-model="sortBy">
          <option value="created">最近创建</option>
          <option value="name">名称 A → Z</option>
        </select>
      </label>
      <span class="lib-count">{{ total }} 个结果</span>
    </div>

    <div v-if="allSkills.length" class="lib-filters">
      <button
        type="button"
        class="lib-filter"
        :class="{ on: !skillFilter }"
        @click="skillFilter = ''"
      >全部技能</button>
      <button
        v-for="s in allSkills"
        :key="s"
        type="button"
        class="lib-filter"
        :class="{ on: skillFilter === s }"
        @click="skillFilter = skillFilter === s ? '' : s"
      >{{ s }}</button>
    </div>

    <p v-if="notice" class="lib-notice">{{ notice }}</p>

    <div class="lib-body">
      <section class="lib-sec">
        <h2>我的数字员工 <em>{{ shown.length }}</em></h2>

        <div v-if="shown.length" class="lib-grid">
          <article
            v-for="e in shown"
            :key="e.id"
            class="lib-card"
            @click="enter(e)"
          >
            <div class="lib-card-top">
              <span class="lib-emoji" :class="{ 'lib-avatar-img': !!avatarSrc(e.emoji) }">
                <img v-if="avatarSrc(e.emoji)" :src="avatarSrc(e.emoji)" alt="" />
                <template v-else>{{ e.emoji || (e.name || '?').slice(0, 1) }}</template>
              </span>
              <div class="lib-meta">
                <b>{{ e.name }}</b>
              </div>
              <button class="lib-copy" title="复制数字员工" @click.stop="duplicate(e)">
                <AppIcon name="copy" :size="13" />
              </button>
              <button class="lib-detail" title="员工详情" @click.stop="detail(e)">
                <AppIcon name="info" :size="13" />
              </button>
              <button class="lib-del" title="删除数字员工" @click.stop="remove(e)">✕</button>
            </div>
            <p class="lib-desc">{{ e.desc || '暂无职责描述' }}</p>
            <div class="lib-skills">
              <span v-for="s in e.skills" :key="s" class="lib-skill">{{ s }}</span>
              <span v-if="!e.skills?.length" class="lib-skill lib-skill-empty">未装配技能</span>
            </div>
            <span class="lib-go">进入对话 →</span>
          </article>
        </div>
      </section>

      <p v-if="!employees.length && !loading" class="lib-empty-hint">
        <button type="button" class="lib-empty-btn" @click="showCreate = true">
          <span class="lib-empty-emoji">＋</span>
          <b>还没有数字员工</b>
          <em>选一组技能，造一个专属于你的数字员工</em>
        </button>
      </p>

      <p v-if="(keyword || skillFilter) && !total && employees.length" class="lib-none">
        没有匹配当前条件的数字员工
        <button type="button" class="lib-none-reset" @click="resetFilters">清除筛选</button>
      </p>
    </div>

    <EmployeeCreateModal
      :open="showCreate"
      :existing="employees.map((e) => e.name)"
      @close="showCreate = false"
      @created="onCreated"
    />

    <ConfirmDialog
      :open="!!pendingDelete"
      title="删除员工"
      :message="pendingDelete ? `确认删除数字员工「${pendingDelete.name}」？将同时删除该员工的全部会话记录，不可恢复。` : ''"
      confirm-text="删除"
      @cancel="pendingDelete = null"
      @confirm="confirmRemove"
    />
  </div>
</template>

<style scoped>
.lib {
  height: 100%;
  overflow-y: auto;
  padding: 26px 32px 40px;
  background: var(--bg);
}
.lib-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 16px;
}
.lib-head h1 {
  margin: 0; font-size: 22px; font-weight: 700; color: var(--text); letter-spacing: -.01em;
}
.lib-head p { margin: 5px 0 0; font-size: 12.5px; color: var(--text-muted); }
.lib-new {
  flex-shrink: 0;
  padding: 8px 14px; border-radius: 9px;
  border: none; background: var(--primary); color: #fff;
  font-size: 12.5px; font-family: inherit; font-weight: 500; cursor: pointer;
}
.lib-new { display: inline-flex; align-items: center; gap: 5px; }
.lib-new:hover { opacity: .88; }

.lib-bar {
  display: flex; align-items: center; gap: 12px;
  margin: 18px 0 6px;
}
.lib-search {
  position: relative;
  display: flex; align-items: center; gap: 8px;
  width: 320px; max-width: 56%;
  padding: 7px 10px;
  border: 1px solid var(--border-strong); border-radius: 9px;
  background: var(--bg-secondary);
}
.lib-search svg { width: 14px; height: 14px; color: var(--text-muted); flex-shrink: 0; }
.lib-search input {
  flex: 1; border: none; background: none; outline: none;
  font-size: 12.5px; color: var(--text); font-family: inherit;
}
.lib-clear {
  display: flex; align-items: center; justify-content: center;
  border: none; background: none; cursor: pointer;
  color: var(--text-muted); padding: 0;
}
.lib-clear:hover { color: var(--text); }
.lib-count { font-size: 11.5px; color: var(--text-muted); }
.lib-sort {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11.5px; color: var(--text-muted);
}
.lib-sort select {
  height: 31px; padding: 0 8px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg-secondary); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; outline: none; cursor: pointer;
}
.lib-sort select:focus { border-color: var(--primary-light); }

.lib-filters {
  display: flex; flex-wrap: wrap; gap: 6px;
  margin: 10px 0 0;
}
.lib-filter {
  height: 26px; padding: 0 10px;
  border: 1px solid var(--border); border-radius: 999px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 11.5px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.lib-filter:hover { color: var(--text); border-color: var(--border-strong); }
.lib-filter.on {
  color: var(--nav-active); border-color: var(--primary-light);
  background: var(--accent-soft); font-weight: 600;
}
.lib-notice {
  margin: 12px 0 0;
  padding: 8px 12px;
  border: 1px solid rgba(22, 163, 74, .25); border-radius: 9px;
  background: rgba(22, 163, 74, .10); color: #15803d;
  font-size: 12.5px;
}

.lib-body { margin-top: 6px; }
.lib-sec { margin-top: 20px; }
.lib-sec h2 {
  display: flex; align-items: center; gap: 6px;
  margin: 0 0 10px; font-size: 12.5px; font-weight: 500; color: var(--text-muted);
}
.lib-sec h2 em {
  font-style: normal; font-size: 10px; padding: 0 5px;
  border-radius: 999px; background: var(--bg-tertiary); color: var(--text-muted);
}

.lib-grid {
  display: grid; gap: 10px;
  /* 密排网格（同 Dify / LobeChat 的应用列表）：窄屏 2 列，宽屏自动铺满 */
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
}
.lib-card {
  position: relative;
  display: flex; flex-direction: column; gap: 8px;
  padding: 12px 13px;
  border: 1px solid var(--border-strong); border-radius: 12px;
  background: var(--bg);
  cursor: pointer;
  transition: border-color .12s, box-shadow .12s, transform .12s;
}
.lib-card:hover {
  border-color: var(--accent-ring);
  background: var(--accent-soft);
  box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}
.lib-card-top { display: flex; align-items: center; gap: 9px; }
/* 卡片头像 = 首字渐变色块（与工作台侧栏同款视觉语言） */
.lib-emoji {
  width: 30px; height: 30px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  border-radius: 9px; font-size: 13px; font-weight: 700; color: #fff;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  overflow: hidden;
}
.lib-emoji.lib-avatar-img { background: none; }
.lib-emoji img {
  width: 100%; height: 100%; border-radius: 50%;
  object-fit: cover; display: block;
}
/* 定制化员工不在这里（员工名册 / 法律助手），头像统一走品牌渐变 */.lib-meta { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.lib-meta b {
  font-size: 13px; color: var(--text); font-weight: 600;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
/* 徽标一律中性灰：页面里只保留零星品牌色，别让每张卡都亮一下 */
.lib-badge {
  font-style: normal; font-size: 9.5px; font-weight: 600;
  padding: 1px 5px; border-radius: 4px; width: fit-content;
  color: var(--text-muted); background: var(--bg-tertiary);
}

.lib-desc {
  margin: 0; font-size: 12px; color: var(--text-muted); line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; min-height: 18px;
}
.lib-skills { display: flex; flex-wrap: wrap; gap: 4px; }
.lib-skill {
  font-size: 10.5px; padding: 1px 7px; border-radius: 999px;
  color: var(--text-secondary); background: var(--bg-tertiary);
}
.lib-skill-empty { color: var(--text-muted); background: none; border: 1px dashed var(--border); }
.lib-go {
  font-size: 11px; color: var(--text-muted); opacity: 0;
  transition: opacity .12s;
}
.lib-card:hover .lib-go { opacity: 1; }

.lib-copy {
  position: absolute; top: 9px; right: 55px;
  display: flex; align-items: center; justify-content: center;
  width: 18px; height: 18px;
  border: none; border-radius: 5px; background: none;
  color: var(--text-muted); cursor: pointer;
  opacity: 0;
}
.lib-card:hover .lib-copy { opacity: 1; }
.lib-copy:hover { color: var(--primary); background: var(--bg-tertiary); }

.lib-detail {
  position: absolute; top: 9px; right: 32px;
  display: flex; align-items: center; justify-content: center;
  width: 18px; height: 18px;
  border: none; border-radius: 5px; background: none;
  color: var(--text-muted); cursor: pointer;
  opacity: 0;
}
.lib-card:hover .lib-detail { opacity: 1; }
.lib-detail:hover { color: var(--primary); background: var(--bg-tertiary); }

.lib-del {
  position: absolute; top: 9px; right: 9px;
  width: 18px; height: 18px; line-height: 18px; text-align: center;
  border: none; border-radius: 5px; background: none;
  font-size: 10px; color: var(--text-muted); cursor: pointer;
  opacity: 0;
}
.lib-card:hover .lib-del { opacity: 1; }
.lib-del:hover { color: #ef4444; background: var(--bg-tertiary); }

.lib-empty {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  width: 100%; padding: 26px 16px;
  border: 1px dashed var(--border); border-radius: 12px;
  background: none; cursor: pointer; font-family: inherit;
}
.lib-empty:hover { border-color: var(--text-muted); background: var(--bg-secondary); }
.lib-empty-emoji { font-size: 20px; color: var(--text-muted); }
.lib-empty b { font-size: 13px; color: var(--text); font-weight: 600; }
.lib-empty em { font-style: normal; font-size: 11.5px; color: var(--text-muted); }

.lib-none { margin-top: 24px; font-size: 12.5px; color: var(--text-muted); }
.lib-none-reset {
  margin-left: 8px; border: none; background: none; padding: 0;
  color: var(--nav-active); font-size: 12.5px; font-family: inherit;
  cursor: pointer; text-decoration: underline;
}
.lib-empty-hint { margin: 0; }
.lib-empty-btn {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  width: 100%; padding: 26px 16px;
  border: 1px dashed var(--border); border-radius: 12px;
  background: none; cursor: pointer; font-family: inherit;
}
.lib-empty-btn:hover { border-color: var(--text-muted); background: var(--bg-secondary); }
</style>
