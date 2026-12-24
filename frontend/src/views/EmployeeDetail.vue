<script setup>
// 数字员工详情：基础信息 + 快捷问题 + 系统提示词。
// 系统提示词不再由名称/职责自动拼接，统一在这里手动维护；留空时走 Hermes 默认通用人设。
// 交互参考 Coze / GPTs 的 Agent 配置页：提示词模板、复制员工、去对话测试。
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getEmployee, updateEmployee, duplicateEmployee } from '../api/employees'
import { PRESET_AVATARS, avatarSrc, presetAvatarValue } from '../constants/avatars'
import AppIcon from '../components/AppIcon.vue'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const saving = ref(false)
const duplicating = ref(false)
const error = ref('')
const savedMsg = ref('')
const tplHint = ref('')
const employee = ref(null)
const form = ref({ name: '', desc: '', emoji: '', system_prompt: '', quick_prompts: [] })
let savedTimer = null
let tplTimer = null

const MAX_QUICK_PROMPTS = 6
const MAX_PROMPT = 8000

// 提示词模板（参考 GPTs / Coze 的指令模板：完整骨架 + 可单独插入的分段）
const PROMPT_TEMPLATES = [
  {
    key: 'full',
    label: '完整模板',
    text: '## 角色定位\n你是……，擅长……\n\n## 职责边界\n- 可以处理：……\n- 不处理：……\n\n## 输出格式\n- 先给结论，再给依据\n- 使用分点结构，语言简洁\n\n## 事实约束\n- 不确定的信息要明确说明，不要编造\n- 引用依据时注明出处\n',
  },
  { key: 'role', label: '角色定位', text: '## 角色定位\n你是……，擅长……\n' },
  { key: 'scope', label: '职责边界', text: '## 职责边界\n- 可以处理：……\n- 不处理：……\n' },
  { key: 'format', label: '输出格式', text: '## 输出格式\n- 先给结论，再给依据\n- 使用分点结构，语言简洁\n' },
  { key: 'fact', label: '事实约束', text: '## 事实约束\n- 不确定的信息要明确说明，不要编造\n- 引用依据时注明出处\n' },
]

function applyTemplate(t) {
  const current = form.value.system_prompt
  if (!current.trim()) {
    form.value.system_prompt = t.text
    return
  }
  const heading = t.text.split('\n')[0]
  if (t.key !== 'full' && current.includes(heading)) {
    tplHint.value = `已包含「${t.label}」段落`
    if (tplTimer) clearTimeout(tplTimer)
    tplTimer = setTimeout(() => { tplHint.value = '' }, 2000)
    return
  }
  const merged = `${current.trimEnd()}\n\n${t.text}`
  form.value.system_prompt = merged.slice(0, MAX_PROMPT)
}

/** 快捷问题规范化：去空白、去空项、去重（与后端校验口径一致） */
function normalizePrompts(list) {
  const out = []
  for (const raw of list || []) {
    const text = String(raw ?? '').trim()
    if (text && !out.includes(text)) out.push(text)
  }
  return out
}

const dirty = computed(() => {
  const emp = employee.value
  if (!emp) return false
  return (
    form.value.name.trim() !== (emp.name || '') ||
    form.value.desc.trim() !== (emp.desc || '') ||
    form.value.emoji !== (emp.emoji || '') ||
    form.value.system_prompt.trim() !== (emp.system_prompt || '') ||
    JSON.stringify(normalizePrompts(form.value.quick_prompts)) !==
      JSON.stringify(normalizePrompts(emp.quick_prompts))
  )
})

function fillForm(emp) {
  employee.value = emp
  form.value = {
    name: emp.name || '',
    desc: emp.desc || '',
    emoji: emp.emoji || presetAvatarValue(PRESET_AVATARS[0].id),
    system_prompt: emp.system_prompt || '',
    quick_prompts: Array.isArray(emp.quick_prompts) ? [...emp.quick_prompts] : [],
  }
}

async function load() {
  loading.value = true
  error.value = ''
  savedMsg.value = ''
  try {
    fillForm(await getEmployee(route.params.employeeId))
  } catch (e) {
    employee.value = null
    error.value = e?.response?.data?.detail || e?.response?.data?.message || '员工不存在或已删除'
  } finally {
    loading.value = false
  }
}

function pickAvatar(a) {
  form.value.emoji = presetAvatarValue(a.id)
}

function clearPrompt() {
  form.value.system_prompt = ''
}

function addQuickPrompt() {
  if (form.value.quick_prompts.length >= MAX_QUICK_PROMPTS) return
  form.value.quick_prompts.push('')
}

function removeQuickPrompt(index) {
  form.value.quick_prompts.splice(index, 1)
}

async function save() {
  if (saving.value || !employee.value) return false
  const name = form.value.name.trim()
  if (!name) {
    error.value = '员工名称不能为空'
    return false
  }
  saving.value = true
  error.value = ''
  savedMsg.value = ''
  try {
    const updated = await updateEmployee(employee.value.id, {
      name,
      desc: form.value.desc.trim(),
      emoji: form.value.emoji,
      system_prompt: form.value.system_prompt,
      quick_prompts: normalizePrompts(form.value.quick_prompts),
    })
    fillForm(updated)
    savedMsg.value = '已保存'
    if (savedTimer) clearTimeout(savedTimer)
    savedTimer = setTimeout(() => {
      savedMsg.value = ''
    }, 2500)
    return true
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.response?.data?.message || '保存失败，请稍后重试'
    return false
  } finally {
    saving.value = false
  }
}

/** 去对话测试：有未保存修改时先保存，避免刚写好的提示词丢失 */
async function goTest() {
  if (dirty.value) {
    const ok = await save()
    if (!ok) return
  }
  goBack()
}

function goBack() {
  router.push({
    path: '/',
    query: employee.value ? { employee: employee.value.id } : {},
  })
}

/** 复制一份员工并跳到新员工详情（配置完提示词可直接对照测试） */
async function duplicate() {
  if (duplicating.value || !employee.value) return
  duplicating.value = true
  error.value = ''
  try {
    const copy = await duplicateEmployee(employee.value)
    router.push({ name: 'EmployeeDetail', params: { employeeId: copy.id } })
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.response?.data?.message || '复制失败，请稍后重试'
  } finally {
    duplicating.value = false
  }
}

onMounted(load)
watch(() => route.params.employeeId, (id) => {
  if (id) load()
})
onBeforeUnmount(() => {
  if (savedTimer) clearTimeout(savedTimer)
  if (tplTimer) clearTimeout(tplTimer)
})
</script>

<template>
  <div class="ed">
    <div class="ed-wrap">
      <div class="ed-topbar">
        <button class="ed-back" type="button" @click="goBack">
          <AppIcon name="arrow-right" :size="14" class="ed-back-ico" />
          <span>返回对话</span>
        </button>
        <span class="ed-crumb">工作台 / 员工详情</span>
      </div>

      <p v-if="loading" class="ed-loading">加载中…</p>

      <div v-else-if="!employee" class="ed-missing">
        <div class="ed-missing-badge"><AppIcon name="employee" :size="22" /></div>
        <p class="ed-error">{{ error || '员工不存在或已删除' }}</p>
        <button class="ed-ghost" type="button" @click="goBack">返回对话</button>
      </div>

      <template v-else>
        <header class="ed-hero">
          <span class="ed-hero-avatar" :class="{ 'ed-avatar-img': !!avatarSrc(form.emoji) }">
            <img v-if="avatarSrc(form.emoji)" :src="avatarSrc(form.emoji)" alt="" />
            <template v-else>{{ form.emoji || '🤖' }}</template>
          </span>
          <div class="ed-hero-text">
            <div class="ed-hero-tag">
              <AppIcon name="sparkles" :size="12" />
              <span>数字员工 · Hermes 底座</span>
            </div>
            <h1>{{ form.name || '未命名员工' }}</h1>
            <p>{{ form.desc || '还没有填写一句话职责' }}</p>
          </div>
          <div class="ed-hero-acts">
            <button type="button" class="ed-hero-btn" :disabled="duplicating" @click="duplicate">
              <AppIcon name="copy" :size="13" />
              <span>{{ duplicating ? '复制中…' : '复制一份' }}</span>
            </button>
            <button type="button" class="ed-hero-btn ed-hero-btn-primary" :disabled="saving" @click="goTest">
              <AppIcon name="chat" :size="13" />
              <span>{{ saving ? '保存中…' : '去对话测试' }}</span>
            </button>
          </div>
        </header>

        <div class="ed-grid">
          <form class="ed-main" @submit.prevent="save">
            <!-- 基础信息 -->
            <section class="ed-card">
              <div class="ed-card-head">
                <div>
                  <h2>基础信息</h2>
                  <p>用于侧栏与对话顶栏展示，不参与模型提示词。</p>
                </div>
              </div>

              <div class="ed-block">
                <span class="ed-label">头像</span>
                <div class="ed-avatars">
                  <button
                    v-for="a in PRESET_AVATARS"
                    :key="a.id"
                    type="button"
                    class="ed-avatar"
                    :class="{ 'ed-avatar-on': form.emoji === presetAvatarValue(a.id) }"
                    :title="a.label"
                    :aria-label="a.label"
                    @click="pickAvatar(a)"
                  >
                    <img :src="`/avatars/${a.id}.webp`" :alt="a.label" loading="lazy" />
                  </button>
                </div>
              </div>

              <div class="ed-row">
                <label class="ed-block ed-grow">
                  <span class="ed-label">名称 <i>*</i></span>
                  <input v-model="form.name" maxlength="60" placeholder="例如：合同审查助手" autocomplete="off" />
                </label>
                <label class="ed-block ed-grow">
                  <span class="ed-label">一句话职责</span>
                  <input v-model="form.desc" maxlength="200" placeholder="一句话说明它负责什么" autocomplete="off" />
                </label>
              </div>
            </section>

            <!-- 快捷问题（对话空态） -->
            <section class="ed-card">
              <div class="ed-card-head ed-card-head-prompt">
                <div>
                  <h2>快捷问题</h2>
                  <p>显示在对话空态的「可以这样开始」下方，点击直接发送；留空则不显示。</p>
                </div>
                <div class="ed-prompt-tools">
                  <span class="ed-count">{{ form.quick_prompts.length }} / {{ MAX_QUICK_PROMPTS }}</span>
                </div>
              </div>

              <div class="ed-qp">
                <div v-for="(q, i) in form.quick_prompts" :key="i" class="ed-qp-row">
                  <input
                    v-model="form.quick_prompts[i]"
                    maxlength="60"
                    placeholder="例如：帮我审查一份合同"
                    autocomplete="off"
                    @keydown.enter.prevent="addQuickPrompt"
                  />
                  <button
                    type="button"
                    class="ed-qp-del"
                    title="删除"
                    aria-label="删除这条快捷问题"
                    @click="removeQuickPrompt(i)"
                  >
                    <AppIcon name="x" :size="14" />
                  </button>
                </div>
                <p v-if="!form.quick_prompts.length" class="ed-qp-empty">还没有快捷问题，点击下方按钮添加。</p>
                <button
                  type="button"
                  class="ed-qp-add"
                  :disabled="form.quick_prompts.length >= MAX_QUICK_PROMPTS"
                  @click="addQuickPrompt"
                >
                  <AppIcon name="plus" :size="13" /><span>添加快捷问题</span>
                </button>
              </div>
            </section>

            <!-- 系统提示词 -->
            <section class="ed-card">
              <div class="ed-card-head ed-card-head-prompt">
                <div>
                  <h2>系统提示词</h2>
                  <p>直接写给模型的 system prompt，决定员工的角色、职责边界与回答方式。</p>
                </div>
                <div class="ed-prompt-tools">
                  <span v-if="tplHint" class="ed-tpl-hint">{{ tplHint }}</span>
                  <span class="ed-count" :class="{ 'ed-count-full': form.system_prompt.length >= 8000 }">
                    {{ form.system_prompt.length }} / 8000
                  </span>
                  <button
                    v-if="form.system_prompt"
                    type="button"
                    class="ed-clear"
                    @click="clearPrompt"
                  >清空</button>
                </div>
              </div>

              <div class="ed-tpls">
                <span class="ed-tpls-label"><AppIcon name="sparkles" :size="12" /><span>提示词模板</span></span>
                <button
                  v-for="t in PROMPT_TEMPLATES"
                  :key="t.key"
                  type="button"
                  class="ed-tpl"
                  :title="`插入「${t.label}」`"
                  @click="applyTemplate(t)"
                >{{ t.label }}</button>
              </div>

              <div class="ed-prompt-wrap">
                <textarea
                  v-model="form.system_prompt"
                  maxlength="8000"
                  spellcheck="false"
                  placeholder="在这里编写系统提示词，例如：你是合同审查助手，负责逐条审查合同条款并给出修改建议……"
                ></textarea>
              </div>
              <p class="ed-prompt-foot">
                <AppIcon name="info" :size="12" />
                <span>留空时使用 Hermes 默认的通用数字员工人设；保存后对新对话立即生效。</span>
              </p>

              <footer class="ed-foot">
                <span v-if="error" class="ed-error">{{ error }}</span>
                <span v-else-if="savedMsg" class="ed-status ed-status-ok">
                  <AppIcon name="check" :size="12" /><span>{{ savedMsg }}</span>
                </span>
                <span v-else-if="dirty" class="ed-status ed-status-dirty">有未保存的修改</span>
                <span v-else class="ed-status">已是最新</span>
                <span class="ed-foot-spacer"></span>
                <button type="button" class="ed-ghost" @click="goBack">返回</button>
                <button type="submit" class="ed-save" :disabled="saving || !form.name.trim() || !dirty">
                  {{ saving ? '保存中…' : '保存修改' }}
                </button>
              </footer>
            </section>
          </form>

          <!-- 右侧提示 -->
          <aside class="ed-aside">
            <section class="ed-tip">
              <h3><AppIcon name="sparkles" :size="13" /><span>写作建议</span></h3>
              <ul>
                <li><b>角色定位</b><span>它是谁、擅长什么领域</span></li>
                <li><b>职责边界</b><span>能做什么、哪些问题该拒绝或说明</span></li>
                <li><b>输出格式</b><span>回答结构、篇幅与语气要求</span></li>
                <li><b>事实约束</b><span>不确定时明确说明，不要编造</span></li>
              </ul>
            </section>

            <section class="ed-tip ed-tip-soft">
              <h3><AppIcon name="shield-check" :size="13" /><span>说明</span></h3>
              <p>名称与一句话职责只用于界面展示，不会被自动拼进提示词；系统提示词完全由你在此处控制。</p>
            </section>
          </aside>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.ed {
  height: 100%;
  overflow-y: auto;
  padding: 22px 32px 60px;
  background: var(--bg);
}
.ed-wrap { max-width: 1020px; margin: 0 auto; }

.ed-topbar {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  margin-bottom: 16px;
}
.ed-back {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 5px 10px 5px 6px;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: background-color .12s, color .12s, border-color .12s;
}
.ed-back:hover { color: var(--text); border-color: var(--border-strong); background: var(--bg-secondary); }
.ed-back-ico { transform: rotate(180deg); }
.ed-crumb { font-size: 11.5px; color: var(--text-muted); }

.ed-loading { margin: 28px 0 0; font-size: 13px; color: var(--text-muted); }
.ed-missing {
  margin-top: 40px; display: flex; flex-direction: column; align-items: center; gap: 12px;
  text-align: center;
}
.ed-missing-badge {
  width: 52px; height: 52px; border-radius: 16px;
  display: flex; align-items: center; justify-content: center;
  color: var(--text-muted); background: var(--bg-tertiary);
}

/* 顶部员工名片 */
.ed-hero {
  display: flex; align-items: center; gap: 16px;
  padding: 18px 20px;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: linear-gradient(120deg, var(--bg) 0%, var(--accent-soft) 100%);
}
.ed-hero-avatar {
  width: 58px; height: 58px; border-radius: 50%; flex-shrink: 0; overflow: hidden;
  display: flex; align-items: center; justify-content: center;
  font-size: 26px; color: #fff;
  background: linear-gradient(135deg, var(--primary), var(--primary-light));
  box-shadow: 0 4px 14px var(--accent-ring);
}
.ed-hero-avatar.ed-avatar-img { background: var(--bg); }
.ed-hero-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ed-hero-text { min-width: 0; }
.ed-hero-tag {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 8px; border-radius: 999px;
  background: var(--accent-soft-strong); color: var(--nav-active);
  font-size: 10.5px; font-weight: 600;
  margin-bottom: 6px;
}
.ed-hero-text h1 {
  margin: 0; font-size: 21px; font-weight: 700; color: var(--text);
  letter-spacing: -.01em; line-height: 1.3;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.ed-hero-text p {
  margin: 4px 0 0; font-size: 12.5px; color: var(--text-muted);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.ed-hero-acts {
  margin-left: auto; flex-shrink: 0;
  display: flex; align-items: center; gap: 8px;
}
.ed-hero-btn {
  display: inline-flex; align-items: center; gap: 5px;
  height: 32px; padding: 0 11px;
  border: 1px solid var(--border-strong); border-radius: 9px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ed-hero-btn:hover:not(:disabled) { color: var(--text); border-color: var(--text-muted); }
.ed-hero-btn:disabled { opacity: .5; cursor: not-allowed; }
.ed-hero-btn-primary {
  border-color: var(--accent-ring); background: var(--accent-soft);
  color: var(--nav-active); font-weight: 500;
}
.ed-hero-btn-primary:hover { background: var(--accent-soft-strong); color: var(--nav-active); border-color: var(--primary-light); }

.ed-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 252px;
  gap: 16px;
  align-items: start;
  margin-top: 16px;
}
.ed-main { display: flex; flex-direction: column; gap: 14px; min-width: 0; }

.ed-card {
  display: flex; flex-direction: column; gap: 15px;
  padding: 18px 20px 16px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: var(--bg);
  box-shadow: var(--shadow-sm);
}
.ed-card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.ed-card-head h2 {
  margin: 0; font-size: 14px; font-weight: 600; color: var(--text);
}
.ed-card-head p { margin: 4px 0 0; font-size: 11.5px; line-height: 1.55; color: var(--text-muted); }
.ed-card-head-prompt { align-items: center; }
.ed-prompt-tools { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.ed-count { font-size: 11px; color: var(--text-muted); font-variant-numeric: tabular-nums; }
.ed-count-full { color: #ef4444; }
.ed-clear {
  padding: 3px 8px; border-radius: 6px;
  border: 1px solid var(--border); background: var(--bg);
  color: var(--text-secondary); font-size: 11px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ed-clear:hover { color: #ef4444; border-color: rgba(239, 68, 68, .35); background: rgba(239, 68, 68, .06); }

.ed-block { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
.ed-row { display: flex; gap: 12px; }
.ed-grow { flex: 1; }
.ed-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); }
.ed-label i { font-style: normal; color: #ef4444; margin-left: 1px; }

.ed-block input {
  width: 100%;
  box-sizing: border-box;
  height: 38px;
  padding: 0 12px;
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  background: var(--bg-secondary);
  color: var(--text);
  font-size: 13px;
  font-family: inherit;
  outline: none;
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.ed-block input::placeholder { color: var(--text-muted); }
.ed-block input:focus {
  border-color: var(--primary-light);
  background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}

/* 快捷问题（对话空态推荐） */
.ed-qp { display: flex; flex-direction: column; gap: 8px; }
.ed-qp-row { display: flex; align-items: center; gap: 8px; }
.ed-qp-row input {
  flex: 1; min-width: 0; height: 38px; padding: 0 12px;
  border: 1px solid var(--border-strong); border-radius: 10px;
  background: var(--bg-secondary); color: var(--text);
  font-size: 13px; font-family: inherit; outline: none;
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.ed-qp-row input::placeholder { color: var(--text-muted); }
.ed-qp-row input:focus {
  border-color: var(--primary-light); background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.ed-qp-del {
  width: 32px; height: 32px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--border); border-radius: 8px;
  background: var(--bg); color: var(--text-muted); cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ed-qp-del:hover {
  color: #ef4444; border-color: rgba(239, 68, 68, .35); background: rgba(239, 68, 68, .06);
}
.ed-qp-empty { margin: 0; font-size: 12px; color: var(--text-muted); }
.ed-qp-add {
  align-self: flex-start;
  display: inline-flex; align-items: center; gap: 5px;
  height: 32px; padding: 0 11px;
  border: 1px dashed var(--border-strong); border-radius: 8px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 12px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ed-qp-add:hover:not(:disabled) {
  color: var(--nav-active); border-color: var(--accent-ring); background: var(--accent-soft);
}
.ed-qp-add:disabled { opacity: .45; cursor: not-allowed; }

.ed-avatars { display: flex; flex-wrap: wrap; gap: 7px; }
.ed-avatar {
  width: 38px; height: 38px; padding: 0; overflow: hidden;
  display: flex; align-items: center; justify-content: center;
  border-radius: 50%;
  border: 1px solid var(--border);
  background: var(--bg-secondary);
  cursor: pointer;
  transition: border-color .12s, box-shadow .12s, transform .12s;
}
.ed-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.ed-avatar:hover { border-color: var(--border-strong); transform: translateY(-1px); }
.ed-avatar-on {
  border-color: var(--primary-light);
  box-shadow: 0 0 0 2px var(--accent-ring);
}

/* 提示词模板 */
.ed-tpls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
  margin-top: -4px;
}
.ed-tpls-label {
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 11.5px; font-weight: 600; color: var(--text-muted);
  margin-right: 2px;
}
.ed-tpls-label :deep(svg) { color: var(--nav-active); }
.ed-tpl {
  height: 26px; padding: 0 9px;
  border: 1px dashed var(--border-strong); border-radius: 7px;
  background: var(--bg); color: var(--text-secondary);
  font-size: 11.5px; font-family: inherit; cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ed-tpl:hover {
  color: var(--nav-active); border-color: var(--primary-light);
  background: var(--accent-soft); border-style: solid;
}
.ed-tpl-hint { font-size: 11px; color: #d97706; }

.ed-prompt-wrap {
  position: relative;
  border: 1px solid var(--border-strong);
  border-radius: 12px;
  background: var(--bg-secondary);
  transition: border-color .12s, box-shadow .12s, background-color .12s;
}
.ed-prompt-wrap:focus-within {
  border-color: var(--primary-light);
  background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.ed-prompt-wrap textarea {
  display: block;
  width: 100%;
  box-sizing: border-box;
  min-height: 280px;
  padding: 14px 16px;
  border: none;
  border-radius: 12px;
  background: transparent;
  color: var(--text);
  resize: vertical;
  outline: none;
  font-size: 12.5px;
  line-height: 1.75;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, 'Noto Sans SC', monospace;
}
.ed-prompt-wrap textarea::placeholder { color: var(--text-muted); }

.ed-prompt-foot {
  display: flex; align-items: flex-start; gap: 6px;
  margin: -4px 0 0;
  font-size: 11.5px; line-height: 1.55; color: var(--text-muted);
}
.ed-prompt-foot :deep(svg) { flex-shrink: 0; margin-top: 1px; }

.ed-foot {
  display: flex; align-items: center; gap: 10px;
  padding-top: 13px;
  border-top: 1px solid var(--border);
}
.ed-foot-spacer { flex: 1; }
.ed-status {
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 11.5px; color: var(--text-muted);
}
.ed-status-ok { color: #10b981; }
.ed-status-dirty { color: #d97706; }
.ed-error { font-size: 12px; color: #ef4444; }
.ed-ghost,
.ed-save {
  height: 34px; padding: 0 16px;
  border-radius: 9px;
  font-size: 12.5px; font-family: inherit;
  cursor: pointer;
  transition: background-color .12s, border-color .12s, color .12s, opacity .12s;
}
.ed-ghost { border: 1px solid var(--border-strong); background: var(--bg); color: var(--text-secondary); }
.ed-ghost:hover { color: var(--text); border-color: var(--text-muted); }
.ed-save { border: none; background: var(--primary); color: #fff; font-weight: 500; }
.ed-save:hover:not(:disabled) { background: var(--primary-dark); }
.ed-save:disabled { opacity: .45; cursor: not-allowed; }

/* 右侧提示栏 */
.ed-aside { display: flex; flex-direction: column; gap: 12px; position: sticky; top: 0; }
.ed-tip {
  padding: 14px 15px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--bg);
}
.ed-tip-soft { background: var(--bg-secondary); border-color: var(--border); }
.ed-tip h3 {
  display: flex; align-items: center; gap: 6px;
  margin: 0 0 9px; font-size: 12px; font-weight: 600; color: var(--text-secondary);
}
.ed-tip h3 :deep(svg) { color: var(--nav-active); }
.ed-tip ul {
  margin: 0; padding: 0; list-style: none;
  display: flex; flex-direction: column; gap: 8px;
}
.ed-tip li { display: flex; flex-direction: column; gap: 1px; font-size: 11.5px; line-height: 1.5; }
.ed-tip li b { font-weight: 600; color: var(--text-secondary); }
.ed-tip li span { color: var(--text-muted); }
.ed-tip p { margin: 0; font-size: 11.5px; line-height: 1.65; color: var(--text-muted); }

@media (max-width: 900px) {
  .ed-grid { grid-template-columns: minmax(0, 1fr); }
  .ed-aside { position: static; flex-direction: row; }
  .ed-tip { flex: 1; }
}
@media (max-width: 640px) {
  .ed { padding: 16px 16px 36px; }
  .ed-row { flex-direction: column; }
  .ed-aside { flex-direction: column; }
  .ed-crumb { display: none; }
  .ed-hero { flex-wrap: wrap; }
  .ed-hero-acts { margin-left: 0; width: 100%; }
}
</style>
