/** 当前这次模拟：页头的步骤链接、图谱和人物环境的状态都来自这里 */
import { reactive } from 'vue'
import { checkReport } from '../api/report'
import { getEnvStatus, getRunStatus, getSimulation } from '../api/simulation'
import { addLog } from './log'

const EMPTY = {
  simulationId: null,
  projectId: null,
  graphId: null, // 讨论写入的图谱副本；没有副本时为文档图谱
  status: null,
  peopleReady: false,
  talked: false,
  reportId: null,
  reportCompleted: false,
  peopleAvailable: false,
  rounds: 40 // 下一次讨论的长度
}

export const run = reactive({ ...EMPTY })

export const resetRun = (values = {}) => Object.assign(run, EMPTY, values)

/** 再次读取状态；切换到另一次模拟时先清空 */
export const loadRun = async (simulationId) => {
  if (run.simulationId !== simulationId) resetRun({ simulationId })
  try {
    const [simulation, status, report, environment] = await Promise.all([
      getSimulation(simulationId),
      getRunStatus(simulationId),
      checkReport(simulationId),
      getEnvStatus({ simulation_id: simulationId })
    ])
    if (run.simulationId !== simulationId) return // 期间打开了另一次模拟
    Object.assign(run, {
      projectId: simulation.data.project_id,
      graphId: simulation.data.run_graph_id || simulation.data.graph_id,
      status: simulation.data.status,
      peopleReady: simulation.data.config_generated,
      talked: status.data.current_round > 0,
      reportId: report.data.report_id || null,
      reportCompleted: report.data.report_status === 'completed',
      peopleAvailable: environment.data.env_alive
    })
  } catch (err) {
    addLog(err.message)
  }
}
