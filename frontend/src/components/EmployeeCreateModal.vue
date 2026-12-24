<script setup>
// 新建数字员工弹窗：底座固定 Hermes，起名 + 职责 + 挑头像即可（技能暂不装配）。
// 工作台与「数字员工库」共用，避免两处各写一份表单。
import { computed, nextTick, ref, watch } from 'vue'

import { createEmployee } from '../api/employees'
import { PRESET_AVATARS, avatarSrc, presetAvatarValue } from '../constants/avatars'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 已存在的员工名，用于前端去重提示（后端不做唯一约束）
  existing: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'created'])

// 固定员工头像 = 内置动物头像；「＋」可自行添加 emoji/字符头像
const DEFAULT_EMOJI = presetAvatarValue(PRESET_AVATARS[0].id)
const CUSTOM_KEY = 'employee_custom_emojis'

// 模板起步（参考 GPTs / Coze 的模板广场）：点一下填好名称、职责与头像，可再修改
const TEMPLATES = [
  { id: 'contract', label: '合同审查助手', desc: '逐条审查合同条款，识别风险并给出修改建议', emoji: presetAvatarValue('owl') },
  { id: 'research', label: '法规检索助手', desc: '检索最新法律法规与政策动态，整理要点摘要', emoji: presetAvatarValue('fox') },
  { id: 'draft', label: '文书起草助手', desc: '按模板起草法律文书，保证结构与用语规范', emoji: presetAvatarValue('deer') },
  { id: 'case', label: '案件分析助手', desc: '拆解案件事实与争议焦点，归纳裁判规则', emoji: presetAvatarValue('bear') },
]

function applyTemplate(t) {
  form.value.name = t.label
  form.value.desc = t.desc
  form.value.emoji = t.emoji
  error.value = ''
}

const form = ref({ name: '', desc: '', emoji: DEFAULT_EMOJI })
const customEmojis = ref([])
const customOpen = ref(false)
const customDraft = ref('')
const customInput = ref(null)
const creating = ref(false)
const error = ref('')

const duplicated = computed(() =>
  props.open &&
  form.value.name.trim() &&
  props.existing.some((n) => n === form.value.name.trim())
)

const canSubmit = computed(() => form.value.name.trim().length > 0 && !creating.value)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    form.value = { name: '', desc: '', emoji: DEFAULT_EMOJI }
    error.value = ''
    customOpen.value = false
    customDraft.value = ''
    try {
      const saved = JSON.parse(localStorage.getItem(CUSTOM_KEY) || '[]')
      customEmojis.value = Array.isArray(saved)
        ? saved.filter((x) => typeof x === 'string' && x.trim()).slice(-12)
        : []
    } catch {
      customEmojis.value = []
    }
  }
)

function pickAvatar(a) {
  form.value.emoji = presetAvatarValue(a.id)
  customOpen.value = false
}

function pickEmoji(e) {
  form.value.emoji = e
  customOpen.value = false
}

async function toggleCustom() {
  customOpen.value = !customOpen.value
  if (customOpen.value) {
    customDraft.value = ''
    await nextTick()
    customInput.value?.focus()
  }
}

function addCustom() {
  const val = customDraft.value.trim()
  if (!val) return
  if (!customEmojis.value.includes(val)) {
    customEmojis.value = [...customEmojis.value, val].slice(-12)
    try {
      localStorage.setItem(CUSTOM_KEY, JSON.stringify(customEmojis.value))
    } catch {
      /* localStorage 不可用时仅本次会话生效 */
    }
  }
  form.value.emoji = val
  customOpen.value = false
  customDraft.value = ''
}

function onCustomKey(e) {
  if (e.key === 'Enter') {
    e.preventDefault()
    addCustom()
  }
  if (e.key === 'Escape') {
    e.preventDefault()
    customOpen.value = false
  }
}

async function submit() {
  const name = form.value.name.trim()
  if (!name || creating.value) return
  creating.value = true
  error.value = ''
  try {
    const emp = await createEmployee({
      name,
      desc: form.value.desc.trim(),
      emoji: form.value.emoji || DEFAULT_EMOJI,
      skills: [],
    })
    emit('created', emp)
    emit('close')
  } catch (e) {
    error.value = e?.response?.data?.detail || '创建失败，请稍后重试'
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="ecm-fade">
      <div v-if="props.open" class="ecm-mask" @click.self="emit('close')">
        <div class="ecm-modal" role="dialog" aria-modal="true" aria-labelledby="ecm-title">
          <header class="ecm-head">
            <div class="ecm-head-badge">
              <img v-if="avatarSrc(form.emoji)" :src="avatarSrc(form.emoji)" alt="" />
              <template v-else>{{ form.emoji || '🤖' }}</template>
            </div>
            <div class="ecm-head-text">
              <h3 id="ecm-title">新建数字员工</h3>
              <p>底座固定为 <b>Hermes</b>（通用 Agent 内核），起个名字、挑个头像，就能上岗；系统提示词可在创建后的「员工详情」里单独配置。</p>
            </div>
            <button type="button" class="ecm-close" aria-label="关闭" @click="emit('close')">✕</button>
          </header>

          <div class="ecm-body">
            <div class="ecm-field">
              <span class="ecm-label">从模板开始 <em>可选</em></span>
              <div class="ecm-tpls">
                <button
                  v-for="t in TEMPLATES"
                  :key="t.id"
                  type="button"
                  class="ecm-tpl"
                  :class="{ on: form.name === t.label }"
                  :title="t.desc"
                  @click="applyTemplate(t)"
                >
                  <img :src="avatarSrc(t.emoji)" alt="" />
                  <span>{{ t.label }}</span>
                </button>
              </div>
            </div>

            <label class="ecm-field">
              <span class="ecm-label">名称</span>
              <input
                v-model="form.name"
                maxlength="60"
                placeholder="例如：合同审查助手"
                autocomplete="off"
                @keydown.enter.prevent="submit"
              />
              <em v-if="duplicated" class="ecm-hint">已有同名数字员工，换个名字更好区分</em>
            </label>

            <label class="ecm-field">
              <span class="ecm-label">职责</span>
              <input v-model="form.desc" maxlength="200" placeholder="一句话说明它负责什么" autocomplete="off" />
            </label>

            <div class="ecm-field">
              <span class="ecm-label">头像</span>
              <div class="ecm-avatars">
                <button
                  v-for="a in PRESET_AVATARS"
                  :key="a.id"
                  type="button"
                  class="ecm-avatar"
                  :class="{ 'ecm-avatar-on': form.emoji === presetAvatarValue(a.id) }"
                  :title="a.label"
                  :aria-label="a.label"
                  @click="pickAvatar(a)"
                >
                  <img :src="`/avatars/${a.id}.webp`" :alt="a.label" loading="lazy" />
                </button>
                <button
                  v-for="e in customEmojis"
                  :key="e"
                  type="button"
                  class="ecm-avatar ecm-avatar-char"
                  :class="{ 'ecm-avatar-on': form.emoji === e }"
                  :title="e"
                  @click="pickEmoji(e)"
                >
                  {{ e }}
                </button>
                <button
                  type="button"
                  class="ecm-avatar ecm-avatar-add"
                  :class="{ 'ecm-avatar-on': customOpen }"
                  title="自定义头像"
                  @click="toggleCustom"
                >
                  ＋
                </button>
              </div>
              <div v-if="customOpen" class="ecm-custom">
                <input
                  ref="customInput"
                  v-model="customDraft"
                  maxlength="8"
                  placeholder="输入任意表情或字符，如 🐱"
                  @keydown="onCustomKey"
                />
                <button type="button" class="ecm-custom-ok" @click="addCustom">使用</button>
              </div>
            </div>

            <p v-if="error" class="ecm-error">{{ error }}</p>
          </div>

          <footer class="ecm-foot">
            <button type="button" class="ecm-ghost" @click="emit('close')">取消</button>
            <button type="button" class="ecm-main" :disabled="!canSubmit" @click="submit">
              {{ creating ? '创建中…' : '创建数字员工' }}
            </button>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ecm-mask {
  position: fixed;
  inset: 0;
  z-index: 120;
  padding: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(17, 20, 32, 0.28);
  backdrop-filter: blur(2px);
}

.ecm-modal {
  width: 480px;
  max-width: 100%;
  max-height: 88vh;
  overflow-y: auto;
  border-radius: 18px;
  background: var(--bg);
  box-shadow: var(--shadow-lg), 0 0 0 1px var(--border);
}
.ecm-fade-enter-active,
.ecm-fade-leave-active {
  transition: opacity 0.16s ease;
}
.ecm-fade-enter-active .ecm-modal,
.ecm-fade-leave-active .ecm-modal {
  transition: transform 0.16s ease, opacity 0.16s ease;
}
.ecm-fade-enter-from,
.ecm-fade-leave-to {
  opacity: 0;
}
.ecm-fade-enter-from .ecm-modal,
.ecm-fade-leave-to .ecm-modal {
  transform: scale(0.97) translateY(6px);
}

.ecm-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 20px 20px 14px;
  border-bottom: 1px solid var(--border);
}
.ecm-head-badge {
  width: 46px;
  height: 46px;
  flex-shrink: 0;
  border-radius: 50%;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  line-height: 1;
  background: var(--accent-soft-strong);
  box-shadow: 0 0 0 1px var(--accent-ring);
}
.ecm-head-badge img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.ecm-head-text { flex: 1; min-width: 0; }
.ecm-head-text h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
}
.ecm-head-text p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-muted);
}
.ecm-head-text b { color: var(--text-secondary); font-weight: 600; }
.ecm-close {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 8px;
  background: none;
  color: var(--text-muted);
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
  transition: background-color 0.12s, color 0.12s;
}
.ecm-close:hover { background: var(--bg-tertiary); color: var(--text); }

.ecm-body { padding: 16px 20px 4px; }
.ecm-field { display: flex; flex-direction: column; gap: 7px; margin-bottom: 15px; }
.ecm-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}
.ecm-label em {
  font-style: normal;
  font-weight: 400;
  font-size: 11px;
  color: var(--text-muted);
  margin-left: 4px;
}
.ecm-tpls {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.ecm-tpl {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 9px 0 4px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg);
  color: var(--text-secondary);
  font-size: 12px;
  font-family: inherit;
  cursor: pointer;
  transition: color .12s, border-color .12s, background-color .12s;
}
.ecm-tpl img {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  object-fit: cover;
  display: block;
}
.ecm-tpl:hover { color: var(--text); border-color: var(--border-strong); background: var(--bg-secondary); }
.ecm-tpl.on {
  color: var(--nav-active);
  border-color: var(--primary-light);
  background: var(--accent-soft);
  font-weight: 600;
}
.ecm-field input {
  height: 38px;
  padding: 0 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg-secondary);
  color: var(--text);
  font-size: 13px;
  font-family: inherit;
  outline: none;
  transition: border-color 0.12s, box-shadow 0.12s, background-color 0.12s;
}
.ecm-field input::placeholder { color: var(--text-muted); }
.ecm-field input:focus {
  border-color: var(--primary-light);
  background: var(--bg);
  box-shadow: 0 0 0 3px var(--accent-ring);
}
.ecm-hint { font-style: normal; font-size: 11px; color: #d97706; }

.ecm-avatars {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.ecm-avatar {
  width: 40px;
  height: 40px;
  padding: 0;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  border: 1px solid var(--border);
  background: var(--bg-secondary);
  font-size: 19px;
  line-height: 1;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.12s, background-color 0.12s, transform 0.12s, box-shadow 0.12s;
}
.ecm-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.ecm-avatar:hover { border-color: var(--border-strong); background: var(--bg-tertiary); transform: translateY(-1px); }
.ecm-avatar-char { background: var(--bg); }
.ecm-avatar-on {
  border-color: var(--primary-light);
  background: var(--accent-soft-strong);
  box-shadow: 0 0 0 2px var(--accent-ring);
}
.ecm-avatar-add {
  color: var(--text-muted);
  font-size: 17px;
  border-style: dashed;
  border-color: var(--border-strong);
}
.ecm-avatar-add:hover { color: var(--text); }

.ecm-custom {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 2px;
}
.ecm-custom input {
  flex: 1;
  height: 34px;
  padding: 0 10px;
  border-radius: 9px;
  border: 1px solid var(--border-strong);
  background: var(--bg-secondary);
  color: var(--text);
  font-size: 13px;
  font-family: inherit;
  outline: none;
}
.ecm-custom input:focus { border-color: var(--primary-light); background: var(--bg); }
.ecm-custom-ok {
  height: 34px;
  padding: 0 13px;
  border: none;
  border-radius: 9px;
  background: var(--primary);
  color: #fff;
  font-size: 12.5px;
  font-family: inherit;
  cursor: pointer;
}
.ecm-custom-ok:hover { background: var(--primary-dark); }

.ecm-error { margin: 0 0 10px; font-size: 12px; color: #ef4444; }

.ecm-foot {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding: 14px 20px 20px;
}
.ecm-ghost,
.ecm-main {
  height: 36px;
  padding: 0 18px;
  border-radius: 9px;
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
  transition: background-color 0.12s, border-color 0.12s, color 0.12s, opacity 0.12s;
}
.ecm-ghost {
  border: 1px solid var(--border-strong);
  background: var(--bg);
  color: var(--text-secondary);
}
.ecm-ghost:hover { color: var(--text); border-color: var(--text-muted); }
.ecm-main {
  border: none;
  background: var(--primary);
  color: #fff;
  font-weight: 500;
}
.ecm-main:hover:not(:disabled) { background: var(--primary-dark); }
.ecm-main:disabled { opacity: 0.45; cursor: not-allowed; }
</style>
