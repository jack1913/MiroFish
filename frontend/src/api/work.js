import service from './index'

const POLL_INTERVAL_MS = 2000
const MAX_FAILED_REQUESTS = 15

/** 等待后台工作完成并返回结果；连接短暂中断时继续等待，因为工作已经付费 */
export const waitForTask = async (taskId) => {
  let failedRequests = 0
  while (true) {
    await new Promise(resolve => setTimeout(resolve, POLL_INTERVAL_MS))
    let task
    try {
      task = (await service.get(`/api/graph/task/${taskId}`)).data
      failedRequests = 0
    } catch (err) {
      failedRequests += 1
      // 404：服务器重启后不再有这项工作
      if (err.response?.status === 404 || failedRequests >= MAX_FAILED_REQUESTS) throw err
      continue
    }
    if (task.status === 'failed') throw new Error(task.error)
    if (task.status === 'completed') return { data: task.result }
  }
}

/** 较长的工作只返回 task_id，结果需要另外查询 */
export const finishWork = async (request) => {
  const response = await request
  return response.data?.task_id ? waitForTask(response.data.task_id) : response
}
