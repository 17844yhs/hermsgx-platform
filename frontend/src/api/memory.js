import client from './client'

// ── 法律员工「我的背景」：独立旧单层记忆（不与其他员工共享） ──
export const listMemories = () => client.get('/memory')

export const addMemory = (content, tag) => client.post('/memory', { content, tag })

export const deleteMemory = (key) => client.delete(`/memory/${key}`)

// ── 员工记忆（工作台数字员工）：每个员工各记一份「关于我」的记忆，互不可见 ──
export const listEmployeeMemoryGroups = (ids) =>
  client.get('/memory/employees', { params: { ids: ids.join(',') } })

export const listEmployeeMemories = (employeeId) =>
  client.get(`/memory/employee/${employeeId}`)

export const addEmployeeMemory = (employeeId, content, tag) =>
  client.post(`/memory/employee/${employeeId}`, { content, tag })

export const deleteEmployeeMemory = (employeeId, key) =>
  client.delete(`/memory/employee/${employeeId}/${key}`)

// ── 租户记忆：当前登录账号级别，跨员工共享 ──
export const listTenantMemories = () => client.get('/memory/tenant')

export const addTenantMemory = (content, tag) => client.post('/memory/tenant', { content, tag })

export const deleteTenantMemory = (key) => client.delete(`/memory/tenant/${key}`)

// ── 短期记忆：某段会话的工作记忆（最近轮次 / 摘要 / 案情简报），只读 ──
export const getShortTermMemory = (sessionId) =>
  client.get('/memory/short-term', { params: sessionId ? { session_id: sessionId } : {} })
