<script setup>
// 通用二次确认弹窗：删除这类不可撤销的操作统一走这里，不用浏览器原生 confirm
import { onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: '确认操作' },
  message: { type: String, default: '' },
  confirmText: { type: String, default: '删除' },
  cancelText: { type: String, default: '取消' },
  danger: { type: Boolean, default: true },
  loading: { type: Boolean, default: false },
})
const emit = defineEmits(['confirm', 'cancel'])

function onKey(e) {
  if (e.key === 'Escape') emit('cancel')
}

watch(
  () => props.open,
  (v) => {
    if (v) document.addEventListener('keydown', onKey)
    else document.removeEventListener('keydown', onKey)
  }
)
onBeforeUnmount(() => document.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="cd-mask" @click.self="emit('cancel')">
      <div class="cd-card" role="dialog" aria-modal="true">
        <h2 class="cd-title">{{ title }}</h2>
        <p v-if="message" class="cd-message">{{ message }}</p>
        <div class="cd-actions">
          <button class="cd-btn cd-cancel" @click="emit('cancel')">{{ cancelText }}</button>
          <button
            class="cd-btn cd-confirm"
            :class="{ 'cd-danger': danger }"
            :disabled="loading"
            @click="emit('confirm')"
          >{{ loading ? '处理中…' : confirmText }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.cd-mask {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(17, 20, 32, 0.28);
  backdrop-filter: blur(2px);
}

.cd-card {
  width: 400px;
  max-width: 100%;
  padding: 22px 24px 18px;
  border-radius: 14px;
  background: var(--bg);
  box-shadow: var(--shadow-lg), 0 0 0 1px var(--border);
  animation: cd-in .14s ease-out;
}
@keyframes cd-in {
  from { transform: scale(.97); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

.cd-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--text);
}

.cd-message {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-secondary);
  word-break: break-word;
}

.cd-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 22px;
}

.cd-btn {
  min-width: 64px;
  height: 34px;
  padding: 0 16px;
  border-radius: 8px;
  font-size: 13px;
  font-family: inherit;
  cursor: pointer;
  transition: background-color .12s, border-color .12s, color .12s;
}
.cd-btn:disabled { opacity: .6; cursor: not-allowed; }

.cd-cancel {
  border: 1px solid var(--border-strong);
  background: var(--bg);
  color: var(--text-secondary);
}
.cd-cancel:hover { color: var(--text); border-color: var(--text-muted); }

.cd-confirm { border: none; background: var(--primary); color: #fff; }
.cd-confirm:hover { background: var(--primary-dark); }

/* 删除类操作用红实底，和品牌主色分开：红色只在这个语境出现 */
.cd-confirm.cd-danger { background: #e5484d; }
.cd-confirm.cd-danger:hover { background: #d33b40; }
</style>
