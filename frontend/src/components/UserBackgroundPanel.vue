<script setup>
// 我的背景：法律员工助手的跨会话背景资料（用户主权模式，手动维护）
// 归属在「法律员工助手」内部——这是该员工的输入，不是全局设置；
// 全局「记忆中心」只做三层记忆的只读回顾。
import { ref, watch } from 'vue'
import {
  listEmployeeMemories,
  addEmployeeMemory,
  deleteEmployeeMemory,
} from '../api/memory'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 记忆是「员工维度」的：这份背景只属于当前这个员工，别的员工看不到
  employeeId: { type: String, default: 'legal' },
})
const emit = defineEmits(['close', 'changed'])

const TAGS = ['背景', '偏好', '案件']
const MAX_COUNT = 20
const MAX_CHARS = 500

const items = ref([])
const loading = ref(false)
const submitting = ref(false)
const content = ref('')
const tag = ref('背景')
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await listEmployeeMemories(props.employeeId)
    items.value = res.data.items
  } catch (e) {
    error.value = e.app_message || '加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function submit() {
  const text = content.value.trim()
  if (!text || submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    await addEmployeeMemory(props.employeeId, text, tag.value)
    content.value = ''
    await load()
    emit('changed')
  } catch (e) {
    error.value = e.app_message || e.response?.data?.detail || '添加失败'
  } finally {
    submitting.value = false
  }
}

async function remove(key) {
  error.value = ''
  try {
    await deleteEmployeeMemory(props.employeeId, key)
    await load()
    emit('changed')
  } catch (e) {
    error.value = e.app_message || '删除失败'
  }
}

function day(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getMonth() + 1}/${d.getDate()}`
}

watch(
  () => props.open,
  (v) => { if (v) load() }
)
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="ub-mask" @click.self="emit('close')">
      <aside class="ub-panel">
        <header class="ub-head">
          <div>
            <h2 class="ub-title">我的背景</h2>
            <p class="ub-sub">跨会话保存，法律员工每次回答前都会先读一遍</p>
          </div>
          <button class="ub-close" title="关闭" @click="emit('close')">
            <AppIcon name="x" :size="13" />
          </button>
        </header>

        <div class="ub-body">
          <p class="ub-hint">
            <b>适合写</b>身份与处境、长期情况（收入、用工形式）、案件背景事实。
            <b>不用写</b>本次的具体诉求——提问时直接说就行。
          </p>

          <!-- 添加 -->
          <div class="ub-form">
            <div class="ub-tags">
              <button
                v-for="t in TAGS"
                :key="t"
                class="ub-tag"
                :class="{ 'ub-tag-on': tag === t }"
                @click="tag = t"
              >{{ t }}</button>
            </div>
            <textarea
              v-model="content"
              rows="3"
              maxlength="500"
              placeholder="例如：本人在深圳一家互联网公司工作，月工资 1 万元，公司已拖欠两个月工资"
              class="ub-input"
            ></textarea>
            <div class="ub-form-foot">
              <span class="ub-count">{{ content.length }}/{{ MAX_CHARS }}</span>
              <button
                class="ub-add"
                :disabled="submitting || !content.trim() || items.length >= MAX_COUNT"
                @click="submit"
              >{{ submitting ? '保存中…' : '添加' }}</button>
            </div>
          </div>

          <p v-if="error" class="ub-error">{{ error }}</p>

          <!-- 列表 -->
          <p v-if="loading" class="ub-empty">加载中…</p>
          <p v-else-if="!items.length" class="ub-empty">
            还没有背景资料。写下一条，下一次咨询就不必重复交代。
          </p>
          <ul v-else class="ub-list">
            <li v-for="item in items" :key="item.key" class="ub-item">
              <div class="ub-item-main">
                <span class="ub-item-tag">{{ item.tag }}</span>
                <p class="ub-item-text">{{ item.content }}</p>
              </div>
              <div class="ub-item-side">
                <span class="ub-item-date">{{ day(item.created_at) }}</span>
                <button class="ub-del" title="删除" @click="remove(item.key)">删除</button>
              </div>
            </li>
          </ul>

          <p v-if="items.length >= MAX_COUNT" class="ub-empty">
            已达 {{ MAX_COUNT }} 条上限，删除部分条目后才能继续添加。
          </p>
        </div>
      </aside>
    </div>
  </Teleport>
</template>

<style scoped>
.ub-mask {
  position: fixed;
  inset: 0;
  z-index: 80;
  background: rgba(0, 0, 0, 0.22);
  display: flex;
  justify-content: flex-end;
}

.ub-panel {
  width: 400px;
  max-width: 92vw;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--bg);
  border-left: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
  animation: ub-in .16s ease-out;
}
@keyframes ub-in {
  from { transform: translateX(12px); opacity: .6; }
  to { transform: translateX(0); opacity: 1; }
}

.ub-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 16px 18px 12px;
  border-bottom: 1px solid var(--border);
}
.ub-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}
.ub-sub {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-secondary);
}
.ub-close {
  flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  width: 24px; height: 24px;
  border: none; border-radius: 6px;
  background: none; cursor: pointer;
  color: var(--text-muted);
  font-family: inherit;
}
.ub-close:hover { background: var(--bg-tertiary); color: var(--text); }

.ub-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 18px 22px;
}

.ub-hint {
  margin: 0 0 12px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--bg-secondary);
  font-size: 12px;
  line-height: 1.65;
  color: var(--text-secondary);
}
.ub-hint b { font-weight: 500; color: var(--text); }

.ub-form {
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  padding: 10px;
}
.ub-tags { display: flex; gap: 6px; margin-bottom: 8px; }
.ub-tag {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: none;
  font-size: 11.5px;
  font-family: inherit;
  color: var(--text-secondary);
  cursor: pointer;
}
.ub-tag:hover { color: var(--text); }
.ub-tag-on {
  border-color: transparent;
  background: var(--accent-soft-strong);
  color: var(--text);
  font-weight: 500;
}

.ub-input {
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
.ub-input::placeholder { color: var(--text-muted); }
.ub-input:focus { border-color: var(--accent-ring); box-shadow: 0 0 0 3px var(--accent-soft); }

.ub-form-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}
.ub-count { font-size: 11.5px; color: var(--text-muted); }
.ub-add {
  padding: 5px 14px;
  border: none;
  border-radius: 7px;
  background: var(--primary-dark);
  color: #fff;
  font-size: 12.5px;
  font-family: inherit;
  cursor: pointer;
}
.ub-add:disabled { opacity: .45; cursor: not-allowed; }

.ub-error {
  margin: 10px 0 0;
  font-size: 12px;
  color: #dc2626;
}

.ub-empty {
  margin: 16px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--text-muted);
}

.ub-list {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ub-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--border-strong);
  border-radius: 9px;
}
.ub-item-main { min-width: 0; }
.ub-item-tag {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--bg-secondary);
  color: var(--text-muted);
}
.ub-item-text {
  margin: 5px 0 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}
.ub-item-side {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.ub-item-date { font-size: 11px; color: var(--text-muted); }
.ub-del {
  border: none;
  background: none;
  padding: 0;
  font-size: 11.5px;
  font-family: inherit;
  color: var(--text-muted);
  cursor: pointer;
}
.ub-del:hover { color: #dc2626; }

@media (max-width: 520px) {
  .ub-panel { width: 100%; }
}
</style>
