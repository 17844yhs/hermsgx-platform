// 预设员工头像：使用 /avatars/*.webp 动物头像（已裁圆去水印）。
// 后端 emoji 字段限制 8 个字符，所以存储短码 `@id`（如 @otter），前端再映射成图片地址。
export const PRESET_AVATARS = [
  { id: 'otter', label: '水獭' },
  { id: 'beaver', label: '海狸' },
  { id: 'deer', label: '小鹿' },
  { id: 'panda', label: '小熊猫' },
  { id: 'sheep', label: '小羊' },
  { id: 'raccoon', label: '浣熊' },
  { id: 'corgi', label: '柯基' },
  { id: 'lion', label: '狮子' },
  { id: 'cat', label: '橘猫' },
  { id: 'dolphin', label: '海豚' },
  { id: 'penguin', label: '企鹅' },
  { id: 'owl', label: '猫头鹰' },
  { id: 'rabbit', label: '兔子' },
  { id: 'bear', label: '小熊' },
  { id: 'fox', label: '狐狸' },
]

// 定制化员工专属头像：不出现在新建员工的预设头像网格里，但可被 avatarSrc 解析
export const LEGAL_AVATAR = '@legal'

const PRESET_IDS = new Set([...PRESET_AVATARS.map((a) => a.id), 'legal'])

// 把存储值解析为图片地址；解析不到时返回 ''，由调用方回退成 emoji / 首字
export function avatarSrc(value) {
  if (typeof value !== 'string' || !value) return ''
  if (value.startsWith('@')) {
    const id = value.slice(1)
    return PRESET_IDS.has(id) ? `/avatars/${id}.webp` : ''
  }
  if (value.startsWith('/avatars/') || value.startsWith('data:image/') || /^https?:\/\//.test(value)) {
    return value
  }
  return ''
}

export function presetAvatarValue(id) {
  return `@${id}`
}
