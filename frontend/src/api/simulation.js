import service from './index'
import { finishWork } from './work'

/**
 * 创建模拟
 * @param {Object} data - { project_id, graph_id?, enable_twitter?, enable_reddit? }
 */
export const createSimulation = (data) => {
  return service.post('/api/simulation/create', data)
}

/**
 * 准备模拟环境（异步任务）
 * @param {Object} data - { simulation_id, entity_types?, use_llm_for_profiles?, parallel_profile_count?, force_regenerate? }
 */
export const prepareSimulation = (data) => {
  return service.post('/api/simulation/prepare', data)
}

/**
 * 查询准备任务进度
 * @param {Object} data - { task_id?, simulation_id? }
 */
export const getPrepareStatus = (data) => {
  return service.post('/api/simulation/prepare/status', data)
}

/**
 * 获取模拟状态
 * @param {string} simulationId
 */
export const getSimulation = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}`)
}

/**
 * 获取模拟的 Agent Profiles
 * @param {string} simulationId
 * @param {string} [platform] - 'reddit' | 'twitter'（省略时由后端根据模拟配置自动选择）
 */
export const getSimulationProfiles = (simulationId, platform) => {
  const params = platform ? { platform } : {}
  return service.get(`/api/simulation/${simulationId}/profiles`, { params })
}

/**
 * 实时获取生成中的 Agent Profiles
 * @param {string} simulationId
 * @param {string} [platform] - 'reddit' | 'twitter'（省略时由后端根据模拟配置自动选择）
 */
export const getSimulationProfilesRealtime = (simulationId, platform) => {
  const params = platform ? { platform } : {}
  return service.get(`/api/simulation/${simulationId}/profiles/realtime`, { params })
}

/**
 * 获取模拟配置
 * @param {string} simulationId
 */
export const getSimulationConfig = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/config`)
}

/**
 * 实时获取生成中的模拟配置
 * @param {string} simulationId
 * @returns {Promise} 返回配置信息，包含元数据和配置内容
 */
export const getSimulationConfigRealtime = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/config/realtime`)
}

/**
 * 列出所有模拟
 * @param {string} projectId - 可选，按项目ID过滤
 */
export const listSimulations = (projectId) => {
  const params = projectId ? { project_id: projectId } : {}
  return service.get('/api/simulation/list', { params })
}

/**
 * 启动模拟
 * @param {Object} data - { simulation_id, platform?, max_rounds?, enable_graph_memory_update? }
 */
export const startSimulation = (data) => {
  return service.post('/api/simulation/start', data)
}

/**
 * 停止模拟
 * @param {Object} data - { simulation_id }
 */
export const stopSimulation = (data) => {
  return service.post('/api/simulation/stop', data)
}

/**
 * 获取模拟运行实时状态
 * @param {string} simulationId
 */
export const getRunStatus = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/run-status`)
}

/**
 * 获取模拟运行详细状态（包含最近动作）
 * @param {string} simulationId
 */
export const getRunStatusDetail = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/run-status/detail`)
}

/**
 * 获取模拟中的帖子
 * @param {string} simulationId
 * @param {string} [platform] - 'reddit' | 'twitter'（省略时由后端根据模拟配置自动选择）
 * @param {number} limit - 返回数量
 * @param {number} offset - 偏移量
 */
export const getSimulationPosts = (simulationId, platform, limit = 50, offset = 0) => {
  const params = { limit, offset }
  if (platform) params.platform = platform
  return service.get(`/api/simulation/${simulationId}/posts`, { params })
}

/**
 * 获取模拟时间线（按轮次汇总）
 * @param {string} simulationId
 * @param {number} startRound - 起始轮次
 * @param {number} endRound - 结束轮次
 */
export const getSimulationTimeline = (simulationId, startRound = 0, endRound = null) => {
  const params = { start_round: startRound }
  if (endRound !== null) {
    params.end_round = endRound
  }
  return service.get(`/api/simulation/${simulationId}/timeline`, { params })
}

/**
 * 获取Agent统计信息
 * @param {string} simulationId
 */
export const getAgentStats = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/agent-stats`)
}

/**
 * 获取模拟动作历史
 * @param {string} simulationId
 * @param {Object} params - { limit, offset, platform, agent_id, round_num }
 */
export const getSimulationActions = (simulationId, params = {}) => {
  return service.get(`/api/simulation/${simulationId}/actions`, { params })
}

/**
 * 关闭模拟环境（优雅退出）
 * @param {Object} data - { simulation_id, timeout? }
 */
export const closeSimulationEnv = (data) => {
  return service.post('/api/simulation/close-env', data)
}

/**
 * 获取模拟环境状态
 * @param {Object} data - { simulation_id }
 */
export const getEnvStatus = (data) => {
  return service.post('/api/simulation/env-status', data)
}

/**
 * 讨论后提问；有选项时服务器统计答案
 * @param {Object} data - { question, options, agent_ids, group_answers, keep }
 */
export const askPeople = (simulationId, data) => {
  return finishWork(service.post(`/api/simulation/${simulationId}/ask`, data))
}

/** 最近一次调查，以及仍在进行的调查: { task_id, survey } */
export const getLastSurvey = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/survey`)
}

/** 讨论开始前修改人物: { persona, stance } */
export const changePerson = (simulationId, agentId, data) => {
  return service.post(`/api/simulation/${simulationId}/people/${agentId}`, data)
}

/** 不经过讨论比较几个版本（调用语言模型）: { versions, agent_ids } */
export const testMessages = (simulationId, data) => {
  return finishWork(service.post(`/api/simulation/${simulationId}/message-test`, data))
}

/** 上一次比较，以及仍在进行的比较: { task_id, result } */
export const getMessageTest = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/message-test`)
}

/**
 * 保存讨论计划
 * @param {Object} data - { excluded, events, poll, add_to_graph, token_limit }
 */
export const savePlan = (simulationId, data) => {
  return service.post(`/api/simulation/${simulationId}/plan`, data)
}

/**
 * 用相同的人物创建开场帖子不同的版本
 * @param {Object} data - { name, posts }
 */
export const createVariant = (simulationId, data) => {
  return service.post(`/api/simulation/${simulationId}/variant`, data)
}

export const compareVersions = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/compare`)
}

/** 把所有版本中的反对意见归类并统计人数（调用语言模型） */
export const countThemes = (simulationId) => {
  return finishWork(service.post(`/api/simulation/${simulationId}/themes`))
}

/**
 * 讨论开始前估计 token 用量
 * @param {Object} params - { rounds, excluded, poll, add_to_graph }
 */
export const estimateTokens = (simulationId, params) => {
  return service.get(`/api/simulation/${simulationId}/estimate`, { params })
}

/** 几乎相同或内容空泛的人物 */
export const checkCast = (simulationId, excluded) => {
  return service.get(`/api/simulation/${simulationId}/cast-check`, { params: { excluded: excluded.join(',') } })
}

/** 用已知结果检验模拟（POST 调用语言模型） */
export const getKnownResult = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/known-result`)
}

export const checkKnownResult = (simulationId, outcomes) => {
  return finishWork(service.post(`/api/simulation/${simulationId}/known-result`, { outcomes }))
}

/** 每一步使用的 token */
export const getTokenUsage = (simulationId) => {
  return service.get(`/api/simulation/${simulationId}/usage`)
}

/**
 * 获取历史模拟列表（带项目详情）
 * 用于首页历史项目展示
 * @param {number} limit - 返回数量限制
 */
export const getSimulationHistory = (limit = 20) => {
  return service.get('/api/simulation/history', { params: { limit } })
}

/** 整次运行的下载地址：报告、全部发言、人物和文档 */
export const exportUrl = (simulationId) =>
  `${import.meta.env.VITE_API_BASE_URL || ''}/api/simulation/${simulationId}/export`
