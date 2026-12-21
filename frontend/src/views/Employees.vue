<script setup>
import { useAuthStore } from '../stores/auth'
import AppIcon from '../components/AppIcon.vue'

const auth = useAuthStore()

// 员工名册：只收「定制化」员工——代码开发的固定流程编排体
// 整卡点击进它自己的界面（法律员工 → 法律助手），不进工作台的数字员工列表
const employees = [
  {
    id: 'legal',
    initial: '法',
    name: '法律员工',
    custom: true,        // 定制化：名称后标「定制化」徽标
    role: 'AI Legal Associate',
    desc: '法律咨询 · 案例检索 · 文书生成 · HITL 追问式信息收集',
    stack: ['LangGraph 图编排', '6 节点 + 条件边', 'RAG 混合检索', '质量门控'],
    flow: ['意图识别', 'HITL 追问', '混合检索', '生成回答', '质量门控'],
    loop: true,          // 质量门控不达标回环生成
    online: true,
    // 进法律助手界面（咨询对话 + 案例检索 + 文书生成），不是工作台里开新会话
    to: { path: '/legal' },
  },
]
</script>

<template>
  <div>
    <!-- Hero -->
    <section
      class="relative overflow-hidden"
      :style="{ background: 'linear-gradient(135deg, #0a0a0a 0%, #141414 50%, #1d1d1d 100%)' }"
    >
      <div class="absolute inset-0 opacity-[0.05]">
        <div class="absolute -top-24 -right-24 w-96 h-96 rounded-full border-[40px]" :style="{ borderColor: 'rgba(255, 255, 255, 0.5)' }"></div>
        <div class="absolute -bottom-32 -left-32 w-[500px] h-[500px] rounded-full border-[60px]" :style="{ borderColor: 'rgba(255, 255, 255, 0.5)' }"></div>
      </div>

      <div class="relative max-w-5xl mx-auto px-4 py-12 md:py-14 text-center">
        <h1 class="font-serif text-3xl md:text-4xl font-bold leading-tight text-white mb-4">
          员工名册
          <span :style="{ color: 'rgba(255, 255, 255, 0.55)' }">· 定制化数字员工</span>
        </h1>
        <div class="w-20 h-0.5 mx-auto mb-4" :style="{ backgroundColor: 'rgba(255, 255, 255, 0.55)' }"></div>
        <p class="text-sm md:text-base max-w-2xl mx-auto" :style="{ color: 'rgba(255,255,255,0.75)' }">
          这里的员工都是代码开发的定制化数字员工——固定流程、深度调优、开箱即用。点击卡片进入它自己的界面。
        </p>
      </div>
    </section>

    <!-- 名册网格：整卡可点击跳转 -->
    <section class="max-w-6xl mx-auto px-4 py-10">
      <div class="grid md:grid-cols-2 gap-4">
        <component
          :is="e.online ? 'router-link' : 'div'"
          v-for="e in employees"
          :key="e.id"
          :to="e.online && auth.isLoggedIn ? e.to : undefined"
          class="emp-card rounded-2xl border p-5 flex flex-col"
          :class="{ 'emp-card-link': e.online }"
          :style="{
            backgroundColor: 'var(--bg)',
            borderColor: e.online ? 'var(--primary-light)' : 'var(--border)',
            boxShadow: e.online ? 'var(--shadow-md)' : 'none'
          }"
        >
          <!-- 头部 -->
          <div class="flex items-start gap-3 mb-4">
            <div
              class="w-12 h-12 rounded-xl flex items-center justify-center text-white text-lg font-bold font-serif shrink-0"
              :style="{
                background: e.online ? 'var(--brand-grad)' : 'var(--bg-tertiary)',
                color: e.online ? '#fff' : 'var(--text-muted)',
                boxShadow: e.online ? '0 4px 12px rgba(0, 208, 160, 0.3)' : 'none'
              }"
            >{{ e.initial }}</div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2 flex-wrap">
                <h3 class="font-semibold text-base m-0" :style="{ color: 'var(--text)' }">{{ e.name }}</h3>
                <span v-if="e.custom" class="emp-badge-custom">定制化</span>
                <span
                  class="text-xs px-2 py-0.5 rounded-full"
                  :style="e.online
                    ? { backgroundColor: 'rgba(47, 133, 90, 0.12)', color: '#2f855a' }
                    : { backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-muted)' }"
                >{{ e.online ? '● 在岗' : '即将上线' }}</span>
              </div>
              <p class="text-xs m-0 mt-0.5 tracking-wide" :style="{ color: 'var(--nav-active)' }">{{ e.role }}</p>
            </div>
            <!-- 跳转指示 -->
            <AppIcon v-if="e.online" class="emp-go" name="chevron-right" :size="16" />
          </div>

          <p class="text-sm leading-relaxed mb-3" :style="{ color: 'var(--text-secondary)' }">{{ e.desc }}</p>

          <!-- 编排流程图（LangGraph 节点链） -->
          <div class="emp-flow mb-3" :style="{ opacity: e.online ? 1 : 0.45 }">
            <template v-for="(node, i) in e.flow" :key="node">
              <span
                class="emp-node"
                :style="e.online && i === 0
                  ? { borderColor: 'var(--primary-light)', color: 'var(--text)' }
                  : {}"
              >{{ node }}</span>
              <AppIcon v-if="i < e.flow.length" class="emp-arrow" name="chevron-right" :size="12" />
              <AppIcon v-if="e.loop && i === e.flow.length - 1" class="emp-loop" name="rotate" :size="12" />
            </template>
          </div>

          <!-- 技术栈标签 -->
          <div class="flex flex-wrap gap-1.5 mb-3">
            <span
              v-for="t in e.stack"
              :key="t"
              class="text-xs px-2 py-0.5 rounded-md font-medium"
              :style="t.includes('LangGraph')
                ? { backgroundColor: 'var(--accent-soft)', color: 'var(--nav-active)' }
                : { backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)' }"
            >{{ t }}</span>
          </div>

          <!-- 底部动作 -->
          <div class="mt-auto pt-1 flex items-center justify-between">
            <span class="text-xs" :style="{ color: 'var(--text-muted)' }">{{ e.online ? '点击卡片进入法律助手' : '编制中 · 敬请期待' }}</span>
            <span
              v-if="e.online"
              class="text-xs font-semibold"
              :style="{ color: 'var(--nav-active)' }"
            >{{ auth.isLoggedIn ? '进入法律助手 →' : '登录后进入 →' }}</span>
          </div>
        </component>
      </div>

      <!-- 与通用任务的区隔说明 -->
      <div
        class="mt-6 rounded-xl border px-5 py-4 text-sm flex items-start gap-3"
        :style="{ backgroundColor: 'var(--bg-secondary)', borderColor: 'var(--border)', color: 'var(--text-secondary)' }"
      >
        <AppIcon class="emp-note-ico" name="info" :size="16" />
        <p class="m-0 leading-relaxed">
          名册员工是<b>代码开发的定制化员工</b>，点击即进入它自己的界面；工作台里的
          <router-link to="/employees" class="font-semibold no-underline" :style="{ color: 'var(--nav-active)' }">数字员工</router-link>
          是自由装配模型与 MCP 的通用 Agent。
        </p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.emp-card {
  transition: transform 0.12s, box-shadow 0.12s;
}

/* 定制化徽标：和「在岗」区分开——一个是状态，一个是员工性质 */
.emp-badge-custom {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  color: var(--nav-active);
  background: var(--accent-soft-strong);
}

.emp-card-link {
  text-decoration: none;
  cursor: pointer;
}

.emp-card-link:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-lg);
}

/* 编排流程节点链 */
.emp-flow {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.emp-node {
  font-size: 11.5px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg-secondary);
  color: var(--text-secondary);
  white-space: nowrap;
}

.emp-arrow {
  flex-shrink: 0;
  color: var(--text-muted);
  opacity: .6;
}

/* 回环箭头：压到主色，和流程节点区分开 */
.emp-loop {
  color: var(--accent);
  margin-left: -2px;
}

/* 卡片右上跳转指示 + 底部说明图标 */
.emp-go { color: var(--text-muted); margin-top: 2px; }
.emp-note-ico { color: var(--text-secondary); margin-top: 2px; flex-shrink: 0; }
</style>
