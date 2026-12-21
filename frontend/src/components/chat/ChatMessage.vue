<script setup>
import { computed } from 'vue'
import { marked } from 'marked'

import AppIcon from '../AppIcon.vue'

const props = defineProps({
  message: { type: Object, required: true },
})

const isUser = computed(() => props.message.role === 'user')
const isAssistant = computed(() => props.message.role === 'assistant')

const renderedContent = computed(() => {
  if (!props.message.content) return ''
  return marked(props.message.content, { breaks: true })
})

// 风险等级配色：低=绿 中=黄 高=红
const RISK_COLORS = { '低': '#10b981', '中': '#f59e0b', '高': '#ef4444' }
const riskStyle = computed(() => {
  const level = props.message.meta?.risk_level
  const color = RISK_COLORS[level] || 'var(--text-secondary)'
  return { backgroundColor: color + '1a', color } // 1a = 10% 透明度背景
})
</script>

<template>
  <div class="flex gap-3 px-4 py-5" :class="{ 'flex-row-reverse': isUser }">
    <!-- 头像：用户=靛蓝圆标；AI=品牌渐变 + 白环天平 -->
    <div
      class="w-8 h-8 rounded-full flex-shrink-0 flex items-center justify-center text-sm font-medium text-white"
      :style="isUser
        ? { backgroundColor: 'var(--primary)' }
        : {
            background: 'var(--brand-grad)',
            boxShadow: 'inset 0 0 0 1px rgba(255, 255, 255, 0.45), 0 1px 4px rgba(30, 36, 64, 0.18)',
          }"
    >
      <span v-if="isUser">我</span>
      <AppIcon v-else name="scale" :size="17" :stroke-width="2" />
    </div>

    <!-- 内容区 -->
    <div class="max-w-[75%] min-w-0">
      <!-- 用户消息：实底主色气泡（白字），是整屏唯一的高饱和块 -->
      <div
        v-if="isUser"
        class="px-4 py-2.5 text-sm leading-relaxed"
        :style="{
          backgroundColor: 'var(--primary)',
          color: '#fff',
          borderRadius: '12px 12px 4px 12px',
        }"
      >
        {{ message.content }}
      </div>

      <!-- AI 消息 -->
      <div v-if="isAssistant" class="space-y-2">
        <!-- 阶段进度时间线（Agent 执行阶段实时推送，正文开始输出后整卡隐藏） -->
        <div
          v-if="message.stages && message.stages.length > 0 && !message.content"
          class="px-4 py-3 rounded-2xl space-y-2 text-xs"
          :style="{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)' }"
        >
          <div
            v-for="(s, i) in message.stages"
            :key="s.stage"
            class="flex items-center gap-2"
          >
            <!-- 已完成：绿勾 -->
            <span
              v-if="s.status === 'done'"
              class="flex-shrink-0 font-medium"
              :style="{ color: '#10b981' }"
            >✓</span>
            <!-- 进行中：呼吸灯圆点 -->
            <span
              v-else
              class="w-2 h-2 rounded-full flex-shrink-0 animate-pulse"
              :style="{ backgroundColor: 'var(--primary)' }"
            ></span>
            <span :style="s.status === 'done' ? { color: 'var(--text-secondary)' } : { color: 'var(--text)', fontWeight: 500 }">
              {{ s.text }}
            </span>
            <!-- 连接线：非最后一项 -->
            <span
              v-if="i < message.stages.length - 1"
              class="flex-1 h-px"
              :style="{ backgroundColor: 'var(--border)' }"
            ></span>
          </div>
        </div>

        <!-- 正在流式输出或已有内容：白卡片 + 冷灰描边（同参考产品的回答块） -->
        <div
          v-if="message.content"
          class="px-4 py-2.5 text-sm leading-relaxed markdown-body"
          :style="{
            backgroundColor: 'var(--bg)',
            border: '1px solid var(--border-strong)',
            color: 'var(--text)',
            borderRadius: '12px',
            boxShadow: 'var(--shadow-sm)',
          }"
        >
          <div v-html="renderedContent"></div>
        </div>
        <div
          v-else-if="!(message.stages && message.stages.length > 0)"
          class="px-4 py-2.5"
          :style="{
            backgroundColor: 'var(--bg)',
            border: '1px solid var(--border)',
            borderRadius: '12px',
            boxShadow: 'var(--shadow-sm)',
          }"
        >
          <span class="inline-block w-2 h-4 rounded" :style="{ backgroundColor: 'var(--text-secondary)' }" style="animation: blink 1s infinite;"></span>
        </div>

        <!-- 回答元数据卡片（结构化输出抽取：结论/风险等级/法条） -->
        <div
          v-if="message.meta && (message.meta.summary || message.meta.applicable_laws?.length)"
          class="px-4 py-3 rounded-xl border text-xs space-y-1.5"
          :style="{
            backgroundColor: 'var(--bg)',
            borderColor: 'var(--border-strong)',
            color: 'var(--text-secondary)',
          }"
        >
          <div class="flex items-center gap-2 flex-wrap">
            <span
              class="px-2 py-0.5 rounded font-medium"
              :style="riskStyle"
            >风险 {{ message.meta.risk_level }}</span>
            <span
              v-for="law in message.meta.applicable_laws"
              :key="law"
              class="px-2 py-0.5 rounded"
              :style="{ backgroundColor: 'var(--bg-secondary)' }"
            >{{ law }}</span>
          </div>
          <div v-if="message.meta.summary" :style="{ color: 'var(--text)' }">
            {{ message.meta.summary }}
          </div>
        </div>

        <!-- 引用来源 -->
        <div v-if="message.sources && message.sources.length > 0" class="px-1">
          <details class="text-xs" :style="{ color: 'var(--text-secondary)' }">
            <summary class="cursor-pointer font-medium">引用来源 ({{ message.sources.length }})</summary>
            <div class="mt-2 space-y-1">
              <div v-for="(src, i) in message.sources" :key="i" class="p-2 rounded" :style="{ backgroundColor: 'var(--bg)' }">
                <div class="font-medium">{{ src.title || `来源 ${i + 1}` }}</div>
                <div v-if="src.content" class="mt-1 line-clamp-3">{{ src.content }}</div>
              </div>
            </div>
          </details>
        </div>

        <!-- token 消耗（每次对话的 LLM 用量，流结束/interrupt 时随 usage 事件到达） -->
        <div
          v-if="message.usage && message.usage.total_tokens"
          class="px-1 text-[11px]"
          :style="{ color: 'var(--text-secondary)' }"
        >
          消耗 {{ message.usage.total_tokens }} tokens
          （输入 {{ message.usage.input_tokens }} / 输出 {{ message.usage.output_tokens }}
          · {{ message.usage.calls }} 次调用）
        </div>
      </div>
    </div>
  </div>
</template>

<style>
@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
</style>