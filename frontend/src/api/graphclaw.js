import client from './client'

// ── 技能连接器（Skill / MCP / Tool / Plugin）──
export async function listSkills() {
  const { data } = await client.get('/graphclaw/skills')
  return data.skills
}

export async function createSkill(payload) {
  const { data } = await client.post('/graphclaw/skills', payload)
  return data
}

export async function updateSkill(id, patch) {
  const { data } = await client.patch(`/graphclaw/skills/${id}`, patch)
  return data
}

export async function deleteSkill(id) {
  const { data } = await client.delete(`/graphclaw/skills/${id}`)
  return data
}

// ── 自动化 ──
export async function listTasks() {
  const { data } = await client.get('/graphclaw/tasks')
  return data.tasks
}

/** 某个自动化的执行历史（按执行时间倒序）GET /api/v1/graphclaw/tasks/{id}/history */
export async function listTaskHistory(taskId) {
  const { data } = await client.get(`/graphclaw/tasks/${taskId}/history`)
  return data.history
}

export async function createTask(payload) {
  const { data } = await client.post('/graphclaw/tasks', payload)
  return data
}

export async function updateTask(id, patch) {
  const { data } = await client.patch(`/graphclaw/tasks/${id}`, patch)
  return data
}

export async function deleteTask(id) {
  const { data } = await client.delete(`/graphclaw/tasks/${id}`)
  return data
}
