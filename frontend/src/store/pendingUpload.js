/**
 * 临时存储待上传的文件和需求
 * 用于首页点击启动引擎后立即跳转，在Process页面再进行API调用
 */
import { reactive } from 'vue'

const state = reactive({
  files: [],
  simulationRequirement: '',
  evidence: '',
  isPending: false,
  // 用户离开后才读完的文档；它还没有模拟，因此不在历史列表中
  readProjectId: null
})

export function setPendingUpload(files, requirement, evidence) {
  state.files = files
  state.simulationRequirement = requirement
  state.evidence = evidence
  state.isPending = true
}

export function getPendingUpload() {
  return {
    files: state.files,
    simulationRequirement: state.simulationRequirement,
    evidence: state.evidence,
    isPending: state.isPending
  }
}

export function clearPendingUpload() {
  state.files = []
  state.simulationRequirement = ''
  state.evidence = ''
  state.isPending = false
}

export default state
