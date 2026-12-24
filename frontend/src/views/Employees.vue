<script setup>
// 员工名册：只收「定制化」员工——代码开发的固定流程编排体
// 整卡点击进它自己的界面（法律员工 → 法律助手），不进工作台的数字员工列表
import { useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'
import { avatarSrc, LEGAL_AVATAR } from '../constants/avatars'
import AppIcon from '../components/AppIcon.vue'

const auth = useAuthStore()
const router = useRouter()

const employees = [
  {
    id: 'legal',
    avatar: LEGAL_AVATAR,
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

function open(e) {
  if (!e.online) return
  if (!auth.isLoggedIn) {
    router.push({ name: 'Login', query: { redirect: e.to.path } })
    return
  }
  router.push(e.to)
}
</script>

<template>
  <div class="emp-page">
    <div class="emp-wrap">
      <header class="emp-head">
        <div class="emp-badge">
          <span class="emp-badge-dot"></span>
          定制化员工 · 代码开发
        </div>
        <h1 class="emp-title">员工名册</h1>
        <p class="emp-sub">
          这里的员工都是代码开发的定制化数字员工——固定流程、深度调优、开箱即用。点击卡片进入它自己的界面。
        </p>
      </header>

      <section class="emp-grid">
        <article
          v-for="e in employees"
          :key="e.id"
          class="emp-card"
          :class="{ 'emp-card-link': e.online, 'emp-card-off': !e.online }"
          :tabindex="e.online ? 0 : undefined"
          :role="e.online ? 'link' : undefined"
          @click="open(e)"
          @keydown.enter.prevent="open(e)"
        >
          <div class="emp-card-top">
            <span
              class="emp-avatar"
              :class="{ 'emp-avatar-off': !e.online, 'emp-avatar-img': !!avatarSrc(e.avatar) }"
            >
              <img v-if="avatarSrc(e.avatar)" :src="avatarSrc(e.avatar)" alt="" />
              <template v-else>{{ e.initial }}</template>
            </span>
            <div class="emp-meta">
              <div class="emp-name-row">
                <h3 class="emp-name">{{ e.name }}</h3>
                <span v-if="e.custom" class="emp-badge-custom">定制化</span>
                <span class="emp-status" :class="e.online ? 'on' : 'off'">
                  <i></i>{{ e.online ? '在岗' : '即将上线' }}
                </span>
              </div>
              <p class="emp-role">{{ e.role }}</p>
            </div>
            <AppIcon v-if="e.online" class="emp-go-top" name="chevron-right" :size="16" />
          </div>

          <p class="emp-desc">{{ e.desc }}</p>

          <!-- 编排流程图（LangGraph 节点链） -->
          <div class="emp-flow-block">
            <span class="emp-block-label">编排流程</span>
            <div class="emp-flow">
              <template v-for="(node, i) in e.flow" :key="node">
                <span class="emp-node" :class="{ first: i === 0 }">{{ node }}</span>
                <AppIcon v-if="i < e.flow.length - 1" class="emp-arrow" name="chevron-right" :size="12" />
                <AppIcon v-if="e.loop && i === e.flow.length - 1" class="emp-loop" name="rotate" :size="12" />
              </template>
            </div>
          </div>

          <div class="emp-stack">
            <span
              v-for="t in e.stack"
              :key="t"
              class="emp-tag"
              :class="{ 'emp-tag-brand': t.includes('LangGraph') }"
            >{{ t }}</span>
          </div>

          <div class="emp-card-foot">
            <span class="emp-foot-hint">{{ e.online ? '点击卡片进入法律助手' : '编制中 · 敬请期待' }}</span>
            <span v-if="e.online" class="emp-cta">{{ auth.isLoggedIn ? '进入法律助手 →' : '登录后进入 →' }}</span>
          </div>
        </article>
      </section>

      <div class="emp-note">
        <AppIcon class="emp-note-ico" name="info" :size="15" />
        <p>
          名册员工是<b>代码开发的定制化员工</b>，点击即进入它自己的界面；工作台里的
          <router-link to="/employees" class="emp-note-link">数字员工</router-link>
          是自由装配模型与技能的通用 Agent。
        </p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.emp-page {
  height: 100%;
  overflow-y: auto;
  padding: 30px 32px 48px;
  background: var(--bg);
}
.emp-wrap { max-width: 920px; margin: 0 auto; }

.emp-head { margin-bottom: 20px; }
.emp-badge {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 4px 11px; margin-bottom: 12px;
  border: 1px solid var(--accent-ring); border-radius: 999px;
  background: var(--accent-soft); color: var(--nav-active);
  font-size: 11px; font-weight: 600; letter-spacing: .05em;
}
.emp-badge-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--accent); }
.emp-title {
  margin: 0;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 28px; font-weight: 700; letter-spacing: -.01em;
  color: var(--text);
}
.emp-sub {
  margin: 8px 0 0; max-width: 640px;
  font-size: 13px; line-height: 1.7; color: var(--text-secondary);
}

.emp-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 14px;
}
.emp-card {
  display: flex; flex-direction: column;
  padding: 18px 18px 14px;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: var(--bg);
  box-shadow: var(--shadow-sm);
  transition: border-color .14s, box-shadow .14s, transform .14s;
}
.emp-card-link { cursor: pointer; }
.emp-card-link:hover,
.emp-card-link:focus-visible {
  border-color: var(--accent-ring);
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
  outline: none;
}
.emp-card-off { opacity: .72; }

.emp-card-top { display: flex; align-items: flex-start; gap: 13px; margin-bottom: 12px; }
.emp-avatar {
  width: 52px; height: 52px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  border-radius: 15px;
  font-family: 'Noto Serif SC', Georgia, serif;
  font-size: 21px; font-weight: 700; color: #fff;
  background: var(--brand-grad);
  box-shadow: 0 4px 12px rgba(0, 208, 160, .26);
}
.emp-avatar-off { background: var(--bg-tertiary); color: var(--text-muted); box-shadow: none; }
.emp-avatar-img { background: none; border-radius: 50%; box-shadow: 0 4px 12px rgba(0, 0, 0, .25); padding: 0; }
.emp-avatar-img img { width: 100%; height: 100%; border-radius: 50%; object-fit: cover; display: block; }
.emp-meta { flex: 1; min-width: 0; }
.emp-name-row { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.emp-name { margin: 0; font-size: 15px; font-weight: 600; color: var(--text); }
.emp-role { margin: 3px 0 0; font-size: 11.5px; letter-spacing: .02em; color: var(--text-muted); }

/* 定制化徽标：和「在岗」区分开——一个是状态，一个是员工性质 */
.emp-badge-custom {
  font-size: 10px; font-weight: 600;
  padding: 1px 6px; border-radius: 4px;
  color: var(--nav-active); background: var(--accent-soft-strong);
}
.emp-status {
  display: inline-flex; align-items: center; gap: 4px;
  font-size: 10.5px; font-weight: 500;
}
.emp-status i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.emp-status.on { color: #15803d; }
.emp-status.on i { box-shadow: 0 0 0 3px rgba(22, 163, 74, .14); }
.emp-status.off { color: var(--text-muted); }
.emp-go-top { color: var(--text-muted); margin-top: 3px; }

.emp-desc {
  margin: 0 0 13px;
  font-size: 12.5px; line-height: 1.65; color: var(--text-secondary);
}

.emp-flow-block { margin-bottom: 12px; }
.emp-block-label {
  display: block; margin-bottom: 6px;
  font-size: 10.5px; font-weight: 600; letter-spacing: .05em; color: var(--text-muted);
}
.emp-flow { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.emp-node {
  font-size: 11px; padding: 3px 9px;
  border: 1px solid var(--border); border-radius: 999px;
  background: var(--bg-secondary); color: var(--text-secondary);
  white-space: nowrap;
}
.emp-node.first { border-color: var(--primary-light); color: var(--text); background: var(--accent-soft); }
.emp-arrow { color: var(--text-muted); opacity: .55; flex-shrink: 0; }
.emp-loop { color: var(--accent); margin-left: -2px; }

.emp-stack { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 13px; }
.emp-tag {
  font-size: 10.5px; padding: 2px 7px; border-radius: 6px; font-weight: 500;
  background: var(--bg-tertiary); color: var(--text-secondary);
}
.emp-tag-brand { background: var(--accent-soft); color: var(--nav-active); }

.emp-card-foot {
  margin-top: auto; padding-top: 10px;
  border-top: 1px solid var(--border);
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
}
.emp-foot-hint { font-size: 11.5px; color: var(--text-muted); }
.emp-cta { font-size: 12px; font-weight: 600; color: var(--nav-active); }

.emp-note {
  display: flex; align-items: flex-start; gap: 9px;
  margin-top: 18px; padding: 14px 16px;
  border: 1px solid var(--border); border-radius: 12px;
  background: var(--bg-secondary);
}
.emp-note-ico { color: var(--text-secondary); margin-top: 2px; flex-shrink: 0; }
.emp-note p { margin: 0; font-size: 12px; line-height: 1.7; color: var(--text-secondary); }
.emp-note b { color: var(--text); font-weight: 600; }
.emp-note-link { color: var(--nav-active); font-weight: 600; text-decoration: none; }
.emp-note-link:hover { text-decoration: underline; }

@media (max-width: 640px) {
  .emp-page { padding: 20px 16px 36px; }
  .emp-title { font-size: 24px; }
  .emp-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
