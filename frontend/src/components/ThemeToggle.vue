<script setup>
import { ref, onMounted } from 'vue'
import AppIcon from './AppIcon.vue'

// 深浅色切换按钮：读写 <html data-theme> + localStorage 持久化
const isDark = ref(false)

onMounted(() => {
  isDark.value = document.documentElement.dataset.theme === 'dark'
})

function toggle() {
  isDark.value = !isDark.value
  document.documentElement.dataset.theme = isDark.value ? 'dark' : 'light'
  localStorage.setItem('theme', isDark.value ? 'dark' : 'light')
}
</script>

<template>
  <button
    @click="toggle"
    class="theme-toggle"
    :title="isDark ? '切换到浅色模式' : '切换到深色模式'"
    :aria-label="isDark ? '切换到浅色模式' : '切换到深色模式'"
  >
    <!-- 暗色下显示太阳（点击切浅色），浅色下显示月亮 -->
    <AppIcon v-if="isDark" name="sun" :size="16" />
    <AppIcon v-else name="moon" :size="16" />
  </button>
</template>

<style scoped>
.theme-toggle {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: none;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  color: var(--text-secondary);
  transition: background-color 0.12s, color 0.12s;
}

.theme-toggle:hover {
  background: var(--bg-tertiary);
  color: var(--text);
}
</style>
