<script setup>
import { nextTick, ref } from 'vue'
import { useChatStore } from '../../stores/chat'
import AppIcon from '../AppIcon.vue'

const props = defineProps({
  placeholder: { type: String, default: '输入您的问题...' },
})

const chat = useChatStore()
const input = ref('')
const inputEl = ref(null)

/** 随内容自动增高，超过 160px 内部滚动（对齐 ChatGPT / Claude 输入框） */
function autoGrow() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 160)}px`
}

function send() {
  const text = input.value.trim()
  if (!text || chat.isStreaming) return
  input.value = ''
  nextTick(autoGrow)
  chat.sendMessage(text)
}

function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}
</script>

<style scoped>
/* 输入区：单层灰底圆角块（同参考产品），不再用「一条分隔线 + 裸输入框」 */
.ci-wrap { padding: 10px 16px 18px; background: var(--bg); }

.ci-box {
  max-width: 56rem;
  margin: 0 auto;
  padding: 12px 12px 9px 16px;
  border: 1px solid var(--border-strong);
  border-radius: 16px;
  background: var(--bg-secondary);
  box-shadow: var(--shadow-sm);
  transition: border-color .15s, box-shadow .15s, background-color .15s;
}
.ci-box:focus-within {
  background: var(--bg);
  border-color: var(--primary-light);
  box-shadow: 0 0 0 3px var(--accent-soft), var(--shadow-md);
}

.ci-input {
  width: 100%;
  padding: 2px 0 10px;
  background: transparent;
  border: none;
  outline: none;
  resize: none;
  font-size: 14px;
  font-family: inherit;
  line-height: 1.6;
}
.ci-input::placeholder { color: var(--text-muted); letter-spacing: .01em; }

.ci-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.ci-hint {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  letter-spacing: .01em;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
/* 按键名做成小键帽：比"Enter 发送 · Shift + Enter"这种中英混排点号串更好读 */
.ci-key {
  font-family: inherit;
  font-size: 11px;
  line-height: 1.5;
  padding: 0 4px;
  border-radius: 4px;
  background: var(--bg-tertiary);
  color: var(--text-secondary);
}

/* 发送 = 主色圆形图标按钮；不可发送时退成灰底灰字，不闪色 */
.ci-send {
  width: 30px; height: 30px;
  flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  border: none; border-radius: 50%;
  background: var(--primary);
  color: #fff;
  cursor: pointer;
  transition: opacity .12s, background-color .12s;
}
.ci-send:hover:not(:disabled) { background: var(--primary-dark); }
.ci-send:disabled {
  background: var(--bg-tertiary);
  color: var(--text-muted);
  cursor: not-allowed;
}

.ci-stop {
  flex-shrink: 0;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg);
  color: #dc2626;
  font-size: 12.5px;
  font-family: inherit;
  cursor: pointer;
}
</style>

<template>
  <div class="ci-wrap">
    <div class="ci-box">
      <textarea
        ref="inputEl"
        v-model="input"
        @keydown="onKeydown"
        @input="autoGrow"
        :placeholder="chat.isStreaming ? '正在回复...' : props.placeholder"
        :disabled="chat.isStreaming"
        rows="1"
        class="ci-input"
        :style="{ color: 'var(--text)', maxHeight: '160px', overflowY: 'auto' }"
      ></textarea>
      <div class="ci-foot">
        <span class="ci-hint"><kbd class="ci-key">Enter</kbd> 发送，<kbd class="ci-key">Shift</kbd> + <kbd class="ci-key">Enter</kbd> 换行</span>
        <button
          v-if="chat.isStreaming"
          class="ci-stop"
          @click="chat.cancelStream()"
        >停止</button>
        <button
          v-else
          class="ci-send"
          :disabled="!input.trim()"
          title="发送"
          @click="send()"
        >
          <AppIcon name="arrow-up" :size="15" :stroke-width="2" />
        </button>
      </div>
    </div>
  </div>
</template>
