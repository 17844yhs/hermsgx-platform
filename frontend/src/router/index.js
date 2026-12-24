import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    // 工作台：左栏员工（技能装配）→ 该员工的会话，主区就是真实对话。
    // graphclaw / agents 作为嵌套子视图渲染在内容区（侧栏常驻，不整页跳转）
    path: '/',
    name: 'Workbench',
    component: () => import('../views/AgentWorkspace.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: 'graphclaw',
        name: 'Orchestrator',
        component: () => import('../views/GraphClaw.vue'),
      },
      {
        // 员工库：员工超过 5 个后，左栏放不下的都在这儿（搜索 + 分组 + 卡片）
        path: 'employees',
        name: 'EmployeeLibrary',
        component: () => import('../views/EmployeeLibrary.vue'),
      },
      {
        // 员工详情：基础信息 + 系统提示词配置
        path: 'employees/:employeeId',
        name: 'EmployeeDetail',
        component: () => import('../views/EmployeeDetail.vue'),
      },
      {
        path: 'agents',
        name: 'Employees',
        component: () => import('../views/Employees.vue'),
      },
      {
        // 记忆中心：三层记忆（员工长期 / 短期 / 租户）回顾，侧栏常驻
        path: 'memory',
        name: 'Memory',
        component: () => import('../views/MemoryManage.vue'),
      },
    ],
  },
  {
    // 定制化员工「法律员工」的界面：法律助手首页（咨询 / 案例检索 / 文书生成）
    path: '/legal',
    name: 'LegalHome',
    component: () => import('../views/Home.vue'),
  },
  {
    // 法律咨询对话：图编排的 legal 员工，不占工作台的数字员工席位
    path: '/legal/chat',
    name: 'LegalChat',
    component: () => import('../views/Chat.vue'),
    meta: { requiresAuth: true },
  },
  {
    // 法律员工的「我的背景」：独立旧单层记忆，与工作台记忆中心分开
    path: '/legal/memory',
    name: 'LegalMemory',
    component: () => import('../views/LegalMemory.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('../views/Register.vue'),
  },
  {
    // 旧链接兼容：/chat、/chat/:sessionId 一律回到工作台（-- 由 query 指定会话）
    path: '/chat/:sessionId?',
    redirect: (to) => ({
      path: '/',
      query: to.params.sessionId ? { session: to.params.sessionId } : {},
    }),
  },
  {
    path: '/documents',
    name: 'Documents',
    component: () => import('../views/DocumentGenerate.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/cases',
    name: 'Cases',
    component: () => import('../views/CaseSearch.vue'),
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 导航守卫
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  if (to.meta.requiresAuth && !token) {
    // 带上原目标：登录后直接回到想去的地方（如「返回工作台」的目标 /）
    next({ name: 'Login', query: { redirect: to.fullPath } })
  } else if ((to.name === 'Login' || to.name === 'Register') && token) {
    next({ name: 'Workbench' })
  } else {
    next()
  }
})

export default router
