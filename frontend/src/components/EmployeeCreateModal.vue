<script setup>
// 新建数字员工弹窗：底座固定 Hermes，技能组合决定这是谁。
// 工作台与「数字员工库」共用，避免两处各写一份表单。
import { computed, ref, watch } from 'vue'

import { createEmployee } from '../api/employees'
import { listSkills } from '../api/graphclaw'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 已存在的员工名，用于前端去重提示（后端不做唯一约束）
  existing: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'created'])

const form = ref({ name: '', desc: '', emoji: '🤖', skills: [] })
const creating = ref(false)
const skillPool = ref([])
const error = ref('')

const duplicated = computed(() =>
  form.value.name.trim() && props.existing.some((n) => n === form.value.name.trim())
)

watch(
  () => props.open,
  async (open) => {
    if (!open) return
    form.value = { name: '', desc: '', emoji: '🤖', skills: [] }
    error.value = ''
    if (!skillPool.value.length) {
      try {
        skillPool.value = await listSkills()
      } catch {
        skillPool.value = []
      }
    }
  }
)

function toggleSkill(name) {
  const i = form.value.skills.indexOf(name)
  if (i >= 0) form.value.skills.splice(i, 1)
  else form.value.skills.push(name)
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
      emoji: form.value.emoji || '🤖',
      skills: [...form.value.skills],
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
  <div v-if="props.open" class="ecm-mask" @click.self="emit('close')">
    <div class="ecm-modal">
      <h3>新建数字员工</h3>
      <p class="ecm-sub">
        底座固定为 <b>Hermes</b>（通用 Agent 内核），技能组合决定它是谁、能做什么。
      </p>

      <label class="ecm-field">
        <span>名称</span>
        <input v-model="form.name" maxlength="60" placeholder="例如：合同审查助手" />
        <em v-if="duplicated" class="ecm-hint">已有同名数字员工，换个名字更好区分</em>
      </label>

      <label class="ecm-field">
        <span>职责</span>
        <input v-model="form.desc" maxlength="200" placeholder="一句话说明它负责什么" />
      </label>

      <label class="ecm-field">
        <span>头像字符</span>
        <input v-model="form.emoji" maxlength="8" placeholder="🤖" class="ecm-emoji" />
      </label>

      <div class="ecm-field">
        <span>技能（决定它能干什么）</span>
        <div class="ecm-skills">
          <button
            v-for="s in skillPool"
            :key="s.id"
            class="ecm-skill"
            :class="{ 'ecm-skill-on': form.skills.includes(s.name) }"
            @click="toggleSkill(s.name)"
          >
            {{ s.name }}
          </button>
          <p v-if="!skillPool.length" class="ecm-empty">技能目录为空，可先去「技能连接器」启用</p>
        </div>
      </div>

      <p v-if="error" class="ecm-error">{{ error }}</p>

      <div class="ecm-foot">
        <button class="ecm-ghost" @click="emit('close')">取消</button>
        <button class="ecm-main" :disabled="!form.name.trim() || creating" @click="submit">
          {{ creating ? '创建中…' : '创建数字员工' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ecm-mask {
  position: fixed; inset: 0; z-index: 80;
  background: rgba(0, 0, 0, .32);
  display: flex; align-items: center; justify-content: center;
  padding: 20px;
}
.ecm-modal {
  width: 520px; max-width: 100%; max-height: 86vh; overflow-y: auto;
  background: var(--bg); border: 1px solid var(--border);
  border-radius: 16px; box-shadow: var(--shadow-lg);
  padding: 20px;
}
.ecm-modal h3 { margin: 0; font-size: 16px; color: var(--text); }
.ecm-sub { margin: 4px 0 16px; font-size: 12px; color: var(--text-muted); }
.ecm-sub b { color: var(--text); font-weight: 600; }
.ecm-field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 14px; }
.ecm-field > span { font-size: 12px; color: var(--text-secondary); font-weight: 500; }
.ecm-field input {
  padding: 8px 11px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--bg-secondary);
  color: var(--text); font-size: 13px; font-family: inherit; outline: none;
}
.ecm-field input:focus { border-color: var(--text-muted); }
.ecm-emoji { width: 90px; }
.ecm-hint { font-style: normal; font-size: 11px; color: #d97706; }
.ecm-skills { display: flex; flex-wrap: wrap; gap: 6px; }
.ecm-skill {
  padding: 5px 11px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--bg);
  color: var(--text-secondary); font-size: 12px; font-family: inherit; cursor: pointer;
}
/* 选中态走灰阶（同全局导航）：技能是"选中"状态，不需要品牌色喊话 */
.ecm-skill-on {
  border-color: var(--accent-ring);
  color: var(--text);
  background: var(--accent-soft-strong);
  font-weight: 500;
}
.ecm-empty { margin: 0; font-size: 12px; color: var(--text-muted); }
.ecm-error { margin: 0 0 10px; font-size: 12px; color: #ef4444; }
.ecm-foot { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }
.ecm-ghost, .ecm-main {
  padding: 8px 16px; border-radius: 9px;
  font-size: 13px; font-family: inherit; cursor: pointer;
}
.ecm-ghost { border: 1px solid var(--border); background: none; color: var(--text-secondary); }
.ecm-main { border: none; background: var(--primary); color: #fff; font-weight: 500; }
.ecm-main:disabled { opacity: .45; cursor: not-allowed; }
</style>
