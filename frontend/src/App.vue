<script setup>
import { ref, watch, computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from './stores/auth'
import ThemeToggle from './components/ThemeToggle.vue'

const auth = useAuthStore()
const route = useRoute()

// 三种上下文：
// - workbench：工作台（'/' 及嵌套子视图）——侧栏全屏接管，无全局顶栏
// - legal：法律助手（/legal、/legal/chat、/documents、/cases、/legal/memory）——
//          用它自己那套「深蓝 + 金」法律视觉与法律导航，与工作台的靛蓝体系分开
// - plain：登录 / 注册——极简顶栏，不抢页面本身的设计
const context = computed(() => {
  const p = route.path
  const workbench = p === '/' || ['/employees', '/agents', '/graphclaw', '/memory'].some((x) => p.startsWith(x))
  if (workbench) return 'workbench'
  if (p.startsWith('/legal') || p.startsWith('/documents') || p.startsWith('/cases')) return 'legal'
  return 'plain'
})

// 移动端菜单（md 以下顶部导航链接隐藏，用汉堡下拉替代）
const mobileMenuOpen = ref(false)
watch(() => route.fullPath, () => { mobileMenuOpen.value = false })
</script>

<template>
  <div class="min-h-screen" :class="{ 'legal-theme': context === 'legal' }" :style="{ backgroundColor: 'var(--bg)' }">
    <!-- ==================== 法律助手：法律专属顶栏 ==================== -->
    <header
      v-if="context === 'legal'"
      class="app-header border-b sticky top-0 z-50 backdrop-blur-md"
      :style="{ borderColor: 'var(--border)', boxShadow: 'var(--shadow-sm)' }"
    >
      <div class="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
        <div class="flex items-center gap-3">
          <router-link to="/legal" class="flex items-center gap-2 no-underline font-semibold text-lg" :style="{ color: 'var(--text)' }">
            <span
              class="w-8 h-8 rounded-lg flex items-center justify-center text-white font-serif"
              :style="{
                background: 'linear-gradient(135deg, var(--primary-light) 0%, var(--primary-dark) 100%)',
                boxShadow: '0 1px 4px rgba(0, 0, 0, 0.25), inset 0 0 0 1px rgba(255, 255, 255, 0.15)'
              }"
            >法</span>
            <span class="font-serif hidden sm:inline">法律咨询助手</span>
            <span class="hidden sm:inline-block w-px h-5 mx-1" :style="{ backgroundColor: 'var(--accent)' }"></span>
            <span class="hidden sm:inline-block text-xs font-normal tracking-wider uppercase" :style="{ color: 'var(--accent)' }">AI Legal</span>
          </router-link>
          <!-- 回到数字工作台：原生 a 整页跳转，不依赖前端路由，点了必定离开法律界面 -->
          <a
            href="/"
            class="inline-flex items-center gap-1.5 text-sm px-3 py-1.5 rounded-md nav-ghost-btn no-underline shrink-0 cursor-pointer"
            title="返回数字工作台"
          >
            <span aria-hidden="true">←</span>
            <span class="hidden md:inline">返回工作台</span>
            <span class="md:hidden">返回</span>
          </a>
        </div>

        <nav class="hidden md:flex items-center gap-1">
          <router-link to="/legal/chat" class="nav-link no-underline text-sm px-3 py-1.5 rounded-md">法律咨询</router-link>
          <router-link to="/documents" class="nav-link no-underline text-sm px-3 py-1.5 rounded-md">文书生成</router-link>
          <router-link to="/cases" class="nav-link no-underline text-sm px-3 py-1.5 rounded-md">案例检索</router-link>
          <router-link to="/legal/memory" class="nav-link no-underline text-sm px-3 py-1.5 rounded-md">我的背景</router-link>
        </nav>

        <div class="flex items-center gap-3">
          <button
            @click="mobileMenuOpen = !mobileMenuOpen"
            class="md:hidden w-9 h-9 rounded-md nav-ghost-btn text-base cursor-pointer"
            aria-label="打开菜单"
          >{{ mobileMenuOpen ? '✕' : '☰' }}</button>
          <template v-if="auth.isLoggedIn">
            <span class="text-sm" :style="{ color: 'var(--text-secondary)' }">{{ auth.nickname }}</span>
            <button @click="auth.logout(); $router.push('/legal')" class="nav-ghost-btn text-sm px-3 py-1.5 rounded-md cursor-pointer">退出</button>
          </template>
          <template v-else>
            <router-link to="/login" class="nav-ghost-btn text-sm px-4 py-1.5 rounded-md no-underline">登录</router-link>
            <router-link to="/register" class="text-sm px-4 py-1.5 rounded-md text-white no-underline transition-all hover:shadow-md" :style="{ backgroundColor: 'var(--primary)' }">注册</router-link>
          </template>
        </div>
      </div>

      <!-- 移动端下拉导航（header 为 sticky 定位上下文，绝对定位不占布局空间） -->
      <div
        v-if="mobileMenuOpen"
        class="md:hidden absolute top-14 left-0 right-0 border-b shadow-lg"
        :style="{ backgroundColor: 'var(--bg)', borderColor: 'var(--border)' }"
      >
        <router-link to="/legal/chat" class="nav-link block px-4 py-3 text-sm no-underline">法律咨询</router-link>
        <router-link to="/documents" class="nav-link block px-4 py-3 text-sm no-underline">文书生成</router-link>
        <router-link to="/cases" class="nav-link block px-4 py-3 text-sm no-underline">案例检索</router-link>
        <router-link to="/legal/memory" class="nav-link block px-4 py-3 text-sm no-underline">我的背景</router-link>
        <router-link to="/" class="nav-link block px-4 py-3 text-sm no-underline">← 返回工作台</router-link>
      </div>
    </header>

    <!-- ==================== 登录 / 注册：极简顶栏 ==================== -->
    <header
      v-else-if="context === 'plain'"
      class="app-header border-b sticky top-0 z-50 backdrop-blur-md"
      :style="{ borderColor: 'var(--border)', boxShadow: 'var(--shadow-sm)' }"
    >
      <div class="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
        <router-link to="/" class="flex items-center gap-2 no-underline font-semibold text-lg" :style="{ color: 'var(--text)' }">
          <span
            class="w-8 h-8 rounded-lg flex items-center justify-center text-white font-bold"
            :style="{ background: 'var(--brand-grad)', boxShadow: '0 1px 4px rgba(67, 83, 232, 0.35), inset 0 0 0 1px rgba(255, 255, 255, 0.2)' }"
          >H</span>
          <span class="font-serif">Hermsgx</span>
        </router-link>

        <div class="flex items-center gap-3">
          <ThemeToggle />
          <template v-if="auth.isLoggedIn">
            <span class="text-sm" :style="{ color: 'var(--text-secondary)' }">{{ auth.nickname }}</span>
            <button @click="auth.logout(); $router.push('/')" class="nav-ghost-btn text-sm px-3 py-1.5 rounded-md cursor-pointer">退出</button>
          </template>
          <template v-else>
            <router-link to="/login" class="nav-ghost-btn text-sm px-4 py-1.5 rounded-md no-underline">登录</router-link>
            <router-link to="/register" class="text-sm px-4 py-1.5 rounded-md text-white no-underline transition-all hover:shadow-md" :style="{ backgroundColor: 'var(--primary)' }">注册</router-link>
          </template>
        </div>
      </div>
    </header>

    <!-- 主内容区 -->
    <main>
      <router-view />
    </main>
  </div>
</template>
