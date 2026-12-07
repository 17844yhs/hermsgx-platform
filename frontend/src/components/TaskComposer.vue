<script setup>
// 任务输入卡（Trae Agent 式）：输入框 + 底部工具条（模型/MCP/技能 弹层标签）
// 空态居中展示、对话态沉底，两处由父组件复用；配置选项与弹层状态组件内自治
import { ref, computed } from 'vue'

const props = defineProps({
  agentName: { type: String, required: true },   // 默认 placeholder 文案
  placeholder: { type: String, default: '' },    // 外部引导语（空态轮换建议），空串时用默认
  model: { type: String, required: true },       // 当前模型（任务锁定后回显）
  mcps: { type: Array, required: true },         // 当前装配 id 列表（引用只读）
  locked: { type: Boolean, default: false },     // 任务创建后配置锁定
  streaming: { type: Boolean, default: false },  // 流式进行中禁发
})

const emit = defineEmits(['send', 'pick-model', 'toggle-tool'])

const models = ['DeepSeek-V3', 'GPT-4o', 'Claude-Sonnet', 'Qwen-Max']   // TODO-BE: 从配置中心拉取
const mcpOptions = [
  { id: 'legal-mcp', label: '法律检索 MCP' },
  { id: 'web', label: '网页搜索' },
]
const skillOptions = [
  { id: 'doc', label: '文档生成 Skill' },
  { id: 'mail', label: '邮件通知' },
]

const draft = ref('')
const addMenuOpen = ref(false)       // ⊕ 装配菜单
const menuSection = ref('mcp')       // 面板内 tab：'mcp' | 'skill'
const modelMenuOpen = ref(false)

const mcpCount = computed(() => props.mcps.filter(id => mcpOptions.some(o => o.id === id)).length)
const skillCount = computed(() => props.mcps.filter(id => skillOptions.some(o => o.id === id)).length)
const totalCount = computed(() => mcpCount.value + skillCount.value)

function closePops() {
  addMenuOpen.value = false
  modelMenuOpen.value = false
}

function pickModel(m) {
  modelMenuOpen.value = false
  emit('pick-model', m)
}

function submit() {
  const text = draft.value.trim()
  if (!text || props.streaming) return
  draft.value = ''
  emit('send', text)
}
</script>

<template>
  <div class="tc-card">
    <textarea
      v-model="draft"
      rows="2"
      class="tc-input"
      :placeholder="placeholder || `给 ${agentName} 下达任务…`"
      @keydown.enter.exact.prevent="submit()"
    ></textarea>
    <div class="tc-bar">
      <!-- ⊕ 装配菜单：MCP 服务 / 技能 二级面板多选（WorkBuddy 式） -->
      <div class="tc-wrap">
        <button
          @click="addMenuOpen = !addMenuOpen; menuSection = 'mcp'"
          class="tc-add"
          :class="{ 'tc-add-on': totalCount }"
          :disabled="locked"
          :title="locked ? '任务创建后配置锁定' : '装配 MCP 服务与技能'"
        >
          <svg class="tc-add-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-width="2" d="M12 5v14M5 12h14" /></svg>
          <span v-if="totalCount" class="tc-badge">{{ totalCount }}</span>
        </button>

        <!-- 单面板装配菜单：顶部 tab 切换 MCP / 技能，不再二级套娃 -->
        <div v-if="addMenuOpen" class="tc-menu">
          <div class="tc-tabs">
            <button
              class="tc-tab"
              :class="{ 'tc-tab-on': menuSection === 'mcp' }"
              @click="menuSection = 'mcp'"
            >MCP 服务<em v-if="mcpCount" class="tc-tab-count">{{ mcpCount }}</em></button>
            <button
              class="tc-tab"
              :class="{ 'tc-tab-on': menuSection === 'skill' }"
              @click="menuSection = 'skill'"
            >技能<em v-if="skillCount" class="tc-tab-count">{{ skillCount }}</em></button>
          </div>
          <div class="tc-list">
            <button
              v-for="o in (menuSection === 'mcp' ? mcpOptions : skillOptions)"
              :key="o.id"
              @click="emit('toggle-tool', o.id)"
              class="tc-item"
              :class="{ 'tc-item-on': mcps.includes(o.id) }"
            >
              <span class="tc-item-label">{{ o.label }}</span>
              <span class="tc-check-box" :class="{ 'tc-check-box-on': mcps.includes(o.id) }">
                <svg v-if="mcps.includes(o.id)" class="tc-check" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" /></svg>
              </span>
            </button>
          </div>
        </div>
      </div>

      <span class="tc-flex"></span>

      <!-- 模型：右下角灰字按钮 + 上弹单选 -->
      <div class="tc-wrap">
        <button
          @click="modelMenuOpen = !modelMenuOpen"
          class="tc-model"
          :disabled="locked"
          :title="locked ? '任务创建后模型锁定' : '选择大模型'"
        >
          {{ model }} <span class="tc-caret">▾</span>
        </button>
        <div v-if="modelMenuOpen" class="tc-pop tc-pop-right">
          <p class="tc-pop-title">大模型</p>
          <button
            v-for="m in models"
            :key="m"
            @click="pickModel(m)"
            class="tc-item"
            :class="{ 'tc-item-on': m === model }"
          >
            {{ m }}
            <svg v-if="m === model" class="tc-check" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" /></svg>
          </button>
        </div>
      </div>

      <!-- 圆形发送 -->
      <button @click="submit()" :disabled="streaming" class="tc-send" :style="streaming ? { opacity: 0.5, cursor: 'wait' } : {}" title="发送任务">
        <svg class="tc-send-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19V5m0 0l-6 6m6-6l6 6" /></svg>
      </button>
    </div>

    <!-- 弹层遮罩：拦截外部点击关闭 -->
    <div v-if="addMenuOpen || modelMenuOpen" class="tc-mask" @click="closePops"></div>
  </div>
</template>

<style scoped>
.tc-card {
  position: relative;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 16px;
  box-shadow: var(--shadow-sm);
  padding: 12px 14px 10px;
  transition: border-color 0.15s, box-shadow 0.15s;
  text-align: left;
}

.tc-card:focus-within {
  border-color: rgba(0, 0, 0, 0.16);
  box-shadow: var(--shadow-md);
}

.tc-input {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 14px;
  line-height: 1.6;
  color: var(--text);
  font-family: inherit;
}

.tc-input::placeholder {
  color: var(--text-muted);
}

.tc-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

.tc-wrap {
  position: relative;
  flex-shrink: 0;
}

/* ── ⊕ 装配按钮 + 竖排菜单 ── */
.tc-add {
  position: relative;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: var(--bg-secondary);
  color: var(--text-secondary);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: border-color 0.12s, color 0.12s;
}

.tc-add:hover:not(:disabled) {
  border-color: var(--primary-light);
  color: var(--text);
}

.tc-add:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* 已装配时品牌绿描边呼应选中态 */
.tc-add-on {
  border-color: var(--text);
  color: var(--nav-active);
}

.tc-add-icon {
  width: 15px;
  height: 15px;
}

/* 右上角装配数徽标 */
.tc-badge {
  position: absolute;
  top: -5px;
  right: -5px;
  min-width: 15px;
  height: 15px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--accent);
  color: #fff;
  font-size: 9px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
}

.tc-menu {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 0;
  width: 264px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: var(--shadow-lg);
  padding: 6px;
  z-index: 70;
}

/* 顶部 tab：MCP 服务 / 技能 */
.tc-tabs {
  display: flex;
  gap: 2px;
  padding: 2px;
  margin-bottom: 6px;
  background: var(--bg-secondary);
  border-radius: 9px;
}

.tc-tab {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 6px 8px;
  border: none;
  border-radius: 7px;
  background: none;
  color: var(--text-muted);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.12s, color 0.12s;
}

.tc-tab:hover {
  color: var(--text-secondary);
}

.tc-tab-on {
  background: var(--bg);
  color: var(--text);
  font-weight: 500;
  box-shadow: var(--shadow-sm);
}

.tc-tab-count {
  font-style: normal;
  font-size: 10px;
  font-weight: 600;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--accent-soft-strong);
  color: var(--nav-active);
}

.tc-list {
  max-height: 232px;
  overflow-y: auto;
  padding: 0 2px 2px;
}

/* ── 模型名：右下角灰字 ── */
.tc-model {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px;
  border-radius: 8px;
  border: none;
  background: none;
  color: var(--text-muted);
  font-size: 12px;
  font-family: inherit;
  cursor: pointer;
  transition: color 0.12s, background-color 0.12s;
}

.tc-model:hover:not(:disabled) {
  color: var(--text);
  background: var(--bg-tertiary);
}

.tc-model:disabled {
  cursor: not-allowed;
  opacity: 0.75;
}

.tc-caret {
  font-size: 10px;
  color: inherit;
}

.tc-flex {
  flex: 1;
}

.tc-send {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: none;
  cursor: pointer;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: var(--accent);
  transition: background-color 0.15s;
}

.tc-send:hover:not(:disabled) {
  transform: translateY(1px);
}

.tc-send-icon {
  width: 16px;
  height: 16px;
}

/* 弹层：向上弹出 */
.tc-mask {
  position: fixed;
  inset: 0;
  z-index: 65;
}

.tc-pop {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 0;
  min-width: 190px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 12px;
  box-shadow: var(--shadow-lg);
  padding: 5px;
  z-index: 70;
}

/* 模型弹层挂在输入卡右侧：靠右对齐防溢出 */
.tc-pop-right {
  left: auto;
  right: 0;
}

.tc-pop-title {
  margin: 4px 10px 2px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-muted);
}

.tc-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: none;
  cursor: pointer;
  font-family: inherit;
  text-align: left;
  font-size: 12.5px;
  color: var(--text-secondary);
}

.tc-item:hover {
  background: var(--bg-tertiary);
}

.tc-item-on {
  color: var(--nav-active);
  font-weight: 500;
  background: var(--bg-secondary);
}

.tc-item-label {
  flex: 1;
  min-width: 0;
}

/* 多选勾选框：未选描边空心，选中薄荷绿实底白勾 */
.tc-check-box {
  width: 16px;
  height: 16px;
  border-radius: 5px;
  border: 1.5px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background-color 0.12s, border-color 0.12s;
}

.tc-check-box-on {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}

.tc-check-box .tc-check {
  margin: 0;
  width: 10px;
  height: 10px;
}

.tc-check {
  margin-left: auto;
  width: 14px;
  height: 14px;
  flex-shrink: 0;
}
</style>
