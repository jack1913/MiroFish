<template>
  <BaseDialog ref="dialog" class="graph-dialog" :label="$t('header.graph')" @close="open = false">
    <GraphPanel v-if="open" :graphData="graphData" :loading="loading" @refresh="load" @close="dialog.close()" />
    <p v-if="error" class="problem" role="alert">{{ error }}</p>
  </BaseDialog>
</template>

<script setup>
import { ref } from 'vue'
import { getGraphData } from '../api/graph'
import { loadRun, run } from '../store/run'
import BaseDialog from './BaseDialog.vue'
import GraphPanel from './GraphPanel.vue'

const dialog = ref(null)
const open = ref(false)
const loading = ref(false)
const graphData = ref(null)
const error = ref('')

const load = async () => {
  loading.value = true
  error.value = ''
  try {
    // 讨论开始时才会创建自己的图谱副本
    if (run.simulationId) await loadRun(run.simulationId)
    graphData.value = (await getGraphData(run.graphId)).data
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

const showModal = () => {
  graphData.value = null
  open.value = true
  dialog.value.showModal()
  load()
}

defineExpose({ showModal })
</script>

<style>
.graph-dialog {
  width: calc(100vw - 32px);
  max-width: none;
  height: calc(100vh - 32px);
  max-height: none;
  padding: 0;
  overflow: hidden;
}
</style>
