<template>
  <WorkflowHeader
    :step="step"
    @open-graph="graph.showModal()"
    @open-technical="technical.showModal()"
    @close-people="closePeople"
  />
  <slot />
  <GraphDialog ref="graph" />
  <TechnicalDetails ref="technical" />
</template>

<script setup>
import { provide, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { closeSimulationEnv } from '../api/simulation'
import { addLog } from '../store/log'
import { run } from '../store/run'
import GraphDialog from './GraphDialog.vue'
import TechnicalDetails from './TechnicalDetails.vue'
import WorkflowHeader from './WorkflowHeader.vue'

const { t } = useI18n()

defineProps({ step: { type: Number, required: true } })

const graph = ref(null)
const technical = ref(null)

// 错误信息旁的链接使用
provide('openTechnical', () => technical.value.showModal())

const closePeople = async () => {
  try {
    await closeSimulationEnv({ simulation_id: run.simulationId })
    run.peopleAvailable = false
  } catch (err) {
    addLog(t('log.closeSimEnvException', { error: err.message }))
    technical.value.showModal()
  }
}
</script>
