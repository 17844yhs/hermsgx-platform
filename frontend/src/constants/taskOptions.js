// 主页任务配置选项：模型 / MCP 服务 / 技能。
// TaskComposer（输入卡弹层）与 Workbench（按装配生成步骤文案）共用同一份，
// 避免两处各写一份出现 id 对不上或引用未定义变量的情况。
// TODO-BE: 改从配置中心拉取（当前为前端固定清单，选择结果不参与后端真实调用）。
export const models = ['DeepSeek-V3', 'GPT-4o', 'Claude-Sonnet', 'Qwen-Max']

export const mcpOptions = [
  { id: 'legal-mcp', label: '法律检索 MCP' },
  { id: 'web', label: '网页搜索' },
]

export const skillOptions = [
  { id: 'doc', label: '文档生成 Skill' },
  { id: 'mail', label: '邮件通知' },
]
