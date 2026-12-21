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
 * 新建员工：名称 + 职责 + 选技能，后端据此生成人设
 * POST /api/v1/employees
 */
export async function createEmployee(payload) {
  const { data } = await client.post('/employees', payload)
  return data
}

/** 删除自建员工（内置员工不可删）DELETE /api/v1/employees/{id} */
export async function deleteEmployee(id) {
  const { data } = await client.delete(`/employees/${id}`)
  return data
}
