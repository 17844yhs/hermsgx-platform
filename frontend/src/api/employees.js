import client from './client'

/**
 * 全量员工：定制化员工（代码开发，如法律员工）+ 数字员工（技能装配）
 * GET /api/v1/employees
 */
export async function getEmployees() {
  const { data } = await client.get('/employees')
  return data.employees
}

/**
 * 数字员工：工作台 / 员工库用。
 * 定制化员工（custom=true）不进工作台列表，入口在员工名册。
 */
export async function getDigitalEmployees() {
  const all = await getEmployees()
  return all.filter((e) => !e.custom)
}

/**
 * 新建员工：名称 + 职责 + 头像，系统提示词在员工详情里单独配置
 * POST /api/v1/employees
 */
export async function createEmployee(payload) {
  const { data } = await client.post('/employees', payload)
  return data
}

/** 员工详情（含系统提示词）GET /api/v1/employees/{id} */
export async function getEmployee(id) {
  const { data } = await client.get(`/employees/${id}`)
  return data
}

/** 更新员工基础信息与系统提示词 PATCH /api/v1/employees/{id} */
export async function updateEmployee(id, payload) {
  const { data } = await client.patch(`/employees/${id}`, payload)
  return data
}

/** 删除自建员工（内置员工不可删）DELETE /api/v1/employees/{id} */
export async function deleteEmployee(id) {
  const { data } = await client.delete(`/employees/${id}`)
  return data
}

/** 复制后的名称：追加「副本」，同名时顺延编号，长度不超过后端 60 字限制 */
export function copyEmployeeName(name, existingNames = []) {
  const base = (name || '数字员工').trim().slice(0, 52)
  let candidate = `${base} 副本`
  let i = 2
  while (existingNames.includes(candidate)) {
    candidate = `${base} 副本 ${i}`
    i += 1
  }
  return candidate.slice(0, 60)
}

/**
 * 复制员工：名称/头像/职责/技能/提示词/快捷问题一并带上（对齐 GPTs / Dify 的「复制应用」）
 * POST /api/v1/employees
 */
export async function duplicateEmployee(emp, existingNames = []) {
  return createEmployee({
    name: copyEmployeeName(emp.name, existingNames),
    desc: emp.desc || '',
    emoji: emp.emoji || '🤖',
    skills: emp.skills || [],
    system_prompt: emp.system_prompt || '',
    quick_prompts: emp.quick_prompts || [],
  })
}
