<template>
  <div class="wf">
    <div class="wf-body">
      <h1>{{ title }}</h1>

      <div v-if="error" class="wf-problem" role="alert">
        <strong>{{ $t('step1.failed') }}</strong>
        {{ error }}
      </div>
      <p v-else-if="!finished" class="wf-muted">{{ $t('step1.waitText') }}</p>
      <p v-else>{{ $t('step1.checkText') }}</p>

      <template v-if="!finished && !error">
        <progress class="wf-progress" max="100" :value="progress"></progress>
        <p class="wf-muted" role="status">{{ message }}</p>
      </template>

      <template v-if="participants.length > 0">
        <h2>{{ $t('step1.participants', { count: participants.length }) }}</h2>
        <ul class="participants">
          <li v-for="name in participants" :key="name">{{ name }}</li>
        </ul>
        <p class="wf-muted">
          {{ $t('step1.graphSize', { nodes: graphData.nodes.length, edges: graphData.edges.length }) }}
        </p>
      </template>

      <div v-if="finished && participants.length < FEW_PARTICIPANTS" class="wf-problem">
        <strong>{{ $t('step1.fewTitle') }}</strong>
        {{ $t('step1.fewText') }}
      </div>

      <p v-if="createError" class="wf-problem" role="alert">{{ createError }}</p>

      <div v-if="finished || error" class="wf-actions">
        <button
          v-if="finished"
          type="button"
          class="wf-button"
          :disabled="creatingSimulation || participants.length === 0"
          @click="createProfiles"
        >
          {{ creatingSimulation ? $t('step1.creating') : $t('step1.createProfiles') }}
        </button>
        <button v-else-if="canRetry" type="button" class="wf-button" @click="$emit('retry')">
          {{ $t('step1.retry') }}
        </button>
        <router-link to="/">{{ $t('step1.otherDocument') }}</router-link>
      </div>

      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { createSimulation } from '../api/simulation'
import TechnicalLog from './TechnicalLog.vue'

const router = useRouter()
const { t, locale } = useI18n()

const props = defineProps({
  currentPhase: { type: Number, default: 0 },
  projectData: Object,
  buildProgress: Object,
  graphData: Object,
  error: String,
  systemLogs: { type: Array, default: () => [] }
})

defineEmits(['retry'])

// 参与者太少时，讨论没有意义
const FEW_PARTICIPANTS = 5

const creatingSimulation = ref(false)
const createError = ref('')

const finished = computed(() => props.currentPhase >= 2 && !props.error && Boolean(props.graphData))
const building = computed(() => props.currentPhase >= 1)
// 文档已分析完，只需重新构建图谱
const canRetry = computed(() => Boolean(props.projectData?.ontology))

const title = computed(() => {
  if (finished.value) return t('step1.titleReady')
  return building.value ? t('step1.titleBuilding') : t('step1.titleReading')
})

const progress = computed(() => building.value ? props.buildProgress?.progress || 0 : undefined)
const message = computed(() => building.value
  ? props.buildProgress?.message || ''
  : t('step1.reading'))

// 只有带具体类型的实体才会成为参与者（与后端 filter_defined_entities 一致）
const participants = computed(() => (props.graphData?.nodes || [])
  .filter(node => (node.labels || []).some(label => label !== 'Entity' && label !== 'Node'))
  .map(node => node.name)
  .sort((a, b) => a.localeCompare(b, locale.value)))

const createProfiles = async () => {
  creatingSimulation.value = true
  createError.value = ''
  try {
    const res = await createSimulation({
      project_id: props.projectData.project_id,
      graph_id: props.projectData.graph_id,
      enable_twitter: true,
      enable_reddit: true
    })
    router.push({ name: 'Simulation', params: { simulationId: res.data.simulation_id } })
  } catch (err) {
    createError.value = t('step1.createFailed', { error: err.message })
  } finally {
    creatingSimulation.value = false
  }
}
</script>

<style scoped>
.participants {
  margin: 10px 0 14px;
  columns: 220px;
  column-gap: 28px;
  list-style: none;
}

.participants li {
  padding: 5px 0;
  border-bottom: 1px solid var(--line);
  break-inside: avoid;
  overflow-wrap: anywhere;
}
</style>
