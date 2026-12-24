<script setup>
// 图标统一走 @lucide/vue（Vue 3 版 Lucide 官方包，tree-shaking 友好）：
// 描边风格、24×24 网格、线宽可调，和产品里已有的圆角线性图标一致。
// 这里只做「语义名 → 图标组件」的映射，页面按语义取名，换图标不用改调用点。
import {
  ArrowRight,
  ArrowUp,
  Brain,
  Check,
  ChevronDown,
  ChevronRight,
  CircleQuestionMark,
  Clock,
  ContactRound,
  Copy,
  FileText,
  History,
  Info,
  LayoutGrid,
  Lock,
  LogOut,
  Menu,
  MessageSquare,
  MessagesSquare,
  Moon,
  Pencil,
  Plug,
  Plus,
  RotateCw,
  Scale,
  Search,
  ShieldCheck,
  ShieldUser,
  SlidersHorizontal,
  Sparkles,
  Star,
  Sun,
  UserRound,
  UsersRound,
  X,
} from '@lucide/vue'
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
  size: { type: [Number, String], default: 16 },
  strokeWidth: { type: [Number, String], default: 1.75 },
})

const MAP = {
  // 左侧导航（对齐参考图的语义）
  chat: MessageSquare,          // 会话
  workbench: LayoutGrid,        // 工作台
  console: SlidersHorizontal,   // 调度台
  employee: UserRound,          // 员工
  corps: UsersRound,            // 员工军团
  'public-employee': ShieldUser, // 公共员工
  'public-corps': ContactRound, // 公共员工军团（Lucide 无「六边形人像」，用名片人像区分层级）
  memory: Brain,                // 记忆
  help: CircleQuestionMark,     // 帮助

  // 现有入口
  users: UsersRound,            // 员工名册
  clock: Clock,                 // 自动化
  history: History,             // 执行历史
  plug: Plug,                   // 技能连接器
  search: Search,
  logout: LogOut,
  plus: Plus,
  'arrow-up': ArrowUp,
  'arrow-right': ArrowRight,

  // 通用动作 / 装饰
  'chevron-down': ChevronDown,
  'chevron-right': ChevronRight,
  'rotate': RotateCw,           // 继续生成 / 重试
  star: Star,                   // 置顶
  x: X,                         // 关闭 / 删除
  copy: Copy,                   // 复制内容
  menu: Menu,                   // 移动端侧栏开关
  edit: Pencil,                 // 编辑
  check: Check,
  info: Info,
  sun: Sun,
  moon: Moon,

  // 业务语义
  'messages': MessagesSquare,   // 法律咨询
  'file-text': FileText,        // 文书生成
  'scale': Scale,               // 法律 / 合规
  'sparkles': Sparkles,         // AI 能力
  'shield-check': ShieldCheck,  // 可靠 / 合规
  lock: Lock,                   // 数据安全
}

const icon = computed(() => MAP[props.name] || CircleQuestionMark)
</script>

<template>
  <component :is="icon" :size="size" :stroke-width="strokeWidth" aria-hidden="true" />
</template>

<style scoped>
/* 图标默认落在文字基线上，跟在文字后面（"开始咨询 →"）不会顶高行盒 */
svg {
  display: inline-block;
  vertical-align: middle;
  flex-shrink: 0;
}
</style>
