<template>
  <WorkflowPage :step="1">
    <main class="page">
      <section class="you">
        <div class="stay">
          <h1>{{ title }}</h1>
          <ProblemNote v-if="error">{{ error }}</ProblemNote>
          <template v-else-if="!finished">
            <progress max="100" :value="building ? buildProgress?.progress || 0 : undefined"></progress>
            <p class="note" role="status">{{ message }}</p>
            <p class="note wait">{{ $t('step1.waitText') }}</p>
          </template>
          <p v-else class="sentence">{{ $t('step1.checkText') }}</p>
          <ProblemNote v-if="createError" :title="$t('step1.createFailed')">{{ createError }}</ProblemNote>

          <div v-if="finished || (error && canRetry)" class="action">
            <button v-if="finished" type="button" class="go" :disabled="creating || participants.length === 0" @click="createProfiles">
              {{ $t(creating ? 'step1.creating' : 'step1.createProfiles') }}
            </button>
            <button v-else type="button" class="go" @click="retryBuild">{{ $t('step1.retry') }}</button>
          </div>
          <div v-if="finished || error" class="quiet"><router-link to="/">{{ $t('step1.otherDocument') }}</router-link></div>
        </div>
      </section>

      <section class="results" :aria-label="$t('step1.participantsTitle')">
        <div v-if="finished && participants.length < FEW_PARTICIPANTS" class="problem few">
          <strong>{{ $t('step1.fewTitle') }}</strong>
          {{ $t('step1.fewText') }}
        </div>
        <template v-if="participants.length">
          <h2>{{ $t('step1.participants', { count: participants.length }) }}</h2>
          <ul>
            <li v-for="name in shown" :key="name">{{ name }}</li>
          </ul>
          <button v-if="participants.length > shown.length" type="button" class="link" @click="showAll = true">
            {{ $t('step2.showAll', { count: participants.length }) }}
          </button>
        </template>
        <p v-else-if="!error" class="note">{{ $t('step1.namesHere') }}</p>
      </section>
    </main>
  </WorkflowPage>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { generateOntology, getProject, buildGraph, getTaskStatus, getGraphData } from '../api/graph'
import pendingUpload, { getPendingUpload, clearPendingUpload } from '../store/pendingUpload'
import { createSimulation } from '../api/simulation'
import ProblemNote from '../components/ProblemNote.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { addLog } from '../store/log'
import { resetRun, run } from '../store/run'

const route = useRoute()
const router = useRouter()
const { t, locale } = useI18n()

// Data State
const currentProjectId = ref(route.params.projectId)
const error = ref('')
const projectData = ref(null)
const graphData = ref(null)
const currentPhase = ref(-1) // -1: Upload, 0: Ontology, 1: Build, 2: Complete
const buildProgress = ref(null)

// Polling timers
let pollTimer = null
let graphPollTimer = null
let active = true

// --- Data Logic ---

const initProject = async () => {
  addLog('Project view initialized.')
  if (currentProjectId.value === 'new') {
    await handleNewProject()
  } else {
    await loadProject()
  }
}

const handleNewProject = async () => {
  const pending = getPendingUpload()
  if (!pending.isPending || pending.files.length === 0) {
    error.value = t('step1.noFile')
    addLog('Error: No pending files found for new project.')
    return
  }
  
  try {
    currentPhase.value = 0
    addLog('Starting ontology generation: Uploading files...')
    
    const formData = new FormData()
    pending.files.forEach(f => formData.append('files', f))
    formData.append('simulation_requirement', pending.simulationRequirement)
    formData.append('evidence', pending.evidence)
    
    const res = await generateOntology(formData)
    if (res.success) {
      clearPendingUpload()
      if (!active) {
        // 不打断用户正在看的页面；首页会显示继续的链接
        pendingUpload.readProjectId = res.data.project_id
        return
      }
      currentProjectId.value = res.data.project_id
      projectData.value = res.data
      
      router.replace({ name: 'Process', params: { projectId: res.data.project_id } })
      addLog(`Ontology generated successfully for project ${res.data.project_id}`)
      await startBuildGraph()
    } else {
      error.value = res.error || 'Ontology generation failed'
      addLog(`Error generating ontology: ${error.value}`)
    }
  } catch (err) {
    error.value = err.message
    addLog(`Exception in handleNewProject: ${err.message}`)
  }
}

const loadProject = async () => {
  if (pendingUpload.readProjectId === currentProjectId.value) pendingUpload.readProjectId = null
  try {
    addLog(`Loading project ${currentProjectId.value}...`)
    const res = await getProject(currentProjectId.value)
    if (res.success) {
      projectData.value = res.data
      updatePhaseByStatus(res.data.status)
      addLog(`Project loaded. Status: ${res.data.status}`)
      
      if (res.data.status === 'ontology_generated' && !res.data.graph_id) {
        await startBuildGraph()
      } else if (res.data.status === 'graph_building' && res.data.graph_build_task_id) {
        currentPhase.value = 1
        startPollingTask(res.data.graph_build_task_id)
      } else if (res.data.status === 'graph_completed' && res.data.graph_id) {
        currentPhase.value = 2
        await loadGraph(res.data.graph_id)
      }
    } else {
      error.value = res.error
      addLog(`Error loading project: ${res.error}`)
    }
  } catch (err) {
    error.value = err.message
    addLog(`Exception in loadProject: ${err.message}`)
  }
}

const updatePhaseByStatus = (status) => {
  switch (status) {
    case 'created':
    case 'ontology_generated': currentPhase.value = 0; break;
    case 'graph_building': currentPhase.value = 1; break;
    case 'graph_completed': currentPhase.value = 2; break;
    case 'failed': error.value = projectData.value.error || t('common.unknownError'); break;
  }
}

const retryBuild = () => {
  error.value = ''
  startBuildGraph()
}

const startBuildGraph = async () => {
  try {
    currentPhase.value = 1
    buildProgress.value = { progress: 0, message: t('progress.startBuildingGraph') }
    addLog('Initiating graph build...')
    
    const res = await buildGraph({ project_id: currentProjectId.value })
    if (res.success) {
      if (res.data.reused && res.data.graph_id) {
        currentPhase.value = 2
        buildProgress.value = null
        const projectRes = await getProject(currentProjectId.value)
        if (projectRes.success) {
          projectData.value = projectRes.data
        }
        await loadGraph(res.data.graph_id)
        return
      }

      addLog(`Graph build task started. Task ID: ${res.data.task_id}`)
      startPollingTask(res.data.task_id)
    } else {
      error.value = res.error
      addLog(`Error starting build: ${res.error}`)
    }
  } catch (err) {
    error.value = err.message
    addLog(`Exception in startBuildGraph: ${err.message}`)
  }
}

const startGraphPolling = () => {
  addLog('Started polling for graph data...')
  fetchGraphData()
  graphPollTimer = setInterval(fetchGraphData, 10000)
}

const fetchGraphData = async () => {
  try {
    // Refresh project info to check for graph_id
    const projRes = await getProject(currentProjectId.value)
    if (projRes.success && projRes.data.graph_id) {
      if (!run.simulationId) run.graphId = projRes.data.graph_id
      const gRes = await getGraphData(projRes.data.graph_id)
      if (gRes.success) {
        graphData.value = gRes.data
        const nodeCount = gRes.data.node_count || gRes.data.nodes?.length || 0
        const edgeCount = gRes.data.edge_count || gRes.data.edges?.length || 0
        addLog(`Graph data refreshed. Nodes: ${nodeCount}, Edges: ${edgeCount}`)
      }
    }
  } catch (err) {
    console.warn('Graph fetch error:', err)
  }
}

const startPollingTask = (taskId) => {
  if (!active) return
  pollTaskStatus(taskId)
  pollTimer = setInterval(() => pollTaskStatus(taskId), 2000)
  startGraphPolling()
}

const pollTaskStatus = async (taskId) => {
  try {
    const res = await getTaskStatus(taskId)
    if (res.success) {
      const task = res.data
      
      // Log progress message if it changed
      if (task.message && task.message !== buildProgress.value?.message) {
        addLog(task.message)
      }
      
      buildProgress.value = { progress: task.progress || 0, message: task.message }
      
      if (task.status === 'completed') {
        addLog('Graph build task completed.')
        stopPolling()
        stopGraphPolling() // Stop polling, do final load
        currentPhase.value = 2
        
        // Final load
        const projRes = await getProject(currentProjectId.value)
        if (projRes.success && projRes.data.graph_id) {
            projectData.value = projRes.data
            await loadGraph(projRes.data.graph_id)
        }
      } else if (task.status === 'failed') {
        stopPolling()
        stopGraphPolling()
        error.value = task.error
        addLog(`Graph build task failed: ${task.error}`)
      }
    }
  } catch (e) {
    if (e.response?.status === 404) {
      // Tasks do not survive a server restart: the build was interrupted.
      stopPolling()
      stopGraphPolling()
      addLog('Graph build was interrupted. Starting it again...')
      await startBuildGraph()
      return
    }
    console.error(e)
  }
}

const loadGraph = async (graphId) => {
    addLog(`Loading full graph data: ${graphId}`)
  try {
    const res = await getGraphData(graphId)
    if (res.success) {
      graphData.value = res.data
      addLog('Graph data loaded successfully.')
    } else {
      error.value = res.error
    }
  } catch (e) {
    error.value = e.message
  }
}

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

const stopGraphPolling = () => {
  if (graphPollTimer) {
    clearInterval(graphPollTimer)
    graphPollTimer = null
    addLog('Graph polling stopped.')
  }
}

// 参与者太少时，讨论没有意义
const FEW_PARTICIPANTS = 5
const FIRST_VISIBLE = 40

const creating = ref(false)
const createError = ref('')
const showAll = ref(false)

const building = computed(() => currentPhase.value >= 1)
const finished = computed(() => currentPhase.value >= 2 && !error.value && Boolean(graphData.value))
// 文档已分析完，只需重新构建图谱
const canRetry = computed(() => Boolean(projectData.value?.ontology))

const title = computed(() => {
  if (error.value) return t('step1.failed')
  if (finished.value) return t('step1.titleReady')
  return t(building.value ? 'step1.titleBuilding' : 'step1.titleReading')
})
const message = computed(() => building.value ? buildProgress.value?.message || '' : t('step1.reading'))

// 只有带具体类型的实体才会成为参与者（与后端 filter_defined_entities 一致）
const participants = computed(() => (graphData.value?.nodes || [])
  .filter(node => (node.labels || []).some(label => label !== 'Entity' && label !== 'Node'))
  .map(node => node.name)
  .sort((a, b) => a.localeCompare(b, locale.value)))
const shown = computed(() => showAll.value ? participants.value : participants.value.slice(0, FIRST_VISIBLE))

// 页头的链接属于当前项目；从同一项目的模拟返回时保留它的步骤
watch(projectData, (project) => {
  if (!project) return
  if (run.projectId !== project.project_id) resetRun({ projectId: project.project_id })
  // 重新构建后图谱的 ID 会改变
  if (!run.simulationId || !run.graphId) run.graphId = project.graph_id
})

const createProfiles = async () => {
  creating.value = true
  createError.value = ''
  try {
    const res = await createSimulation({
      project_id: projectData.value.project_id,
      graph_id: projectData.value.graph_id,
      enable_twitter: true,
      enable_reddit: true
    })
    router.push({ name: 'Simulation', params: { simulationId: res.data.simulation_id } })
  } catch (err) {
    createError.value = err.message
  } finally {
    creating.value = false
  }
}

onMounted(() => {
  if (route.params.projectId === 'new') resetRun()
  initProject()
})

onUnmounted(() => {
  active = false
  stopPolling()
  stopGraphPolling()
})
</script>

<style scoped>
ul {
  margin: 16px 0;
  columns: 240px;
  column-gap: 40px;
}

li {
  padding: 9px 0;
  border-bottom: 1px solid var(--line);
  break-inside: avoid;
  overflow-wrap: anywhere;
}

.wait {
  margin-top: var(--s3);
}

.few {
  margin: 0 0 var(--s5);
}
</style>
