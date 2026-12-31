<template>
  <BaseDialog ref="dialog" :label="$t('header.technical')" @close="open = false">
    <template v-if="open">
      <h2>{{ $t('header.technical') }}</h2>
      <template v-if="run.simulationId">
        <h3>{{ $t('usage.title') }}</h3>
        <TokenUsage :simulationIds="[run.simulationId]" />
      </template>
      <h3>{{ $t('main.technicalLog') }}</h3>
      <ol v-if="logs.length">
        <li v-for="(log, index) in logs" :key="index"><time>{{ log.time }}</time> {{ log.msg }}</li>
      </ol>
      <p v-else class="note">{{ $t('main.logEmpty') }}</p>
      <div class="links"><button type="button" class="link" @click="dialog.close()">{{ $t('common.close') }}</button></div>
    </template>
  </BaseDialog>
</template>

<script setup>
import { ref } from 'vue'
import { logs } from '../store/log'
import { run } from '../store/run'
import BaseDialog from './BaseDialog.vue'
import TokenUsage from './TokenUsage.vue'

const dialog = ref(null)
const open = ref(false)

const showModal = () => {
  open.value = true
  dialog.value.showModal()
}

defineExpose({ showModal })
</script>

<style scoped>
h3 {
  margin-top: var(--s4);
}

ol {
  max-height: 260px;
  margin-top: 10px;
  overflow-y: auto;
  font: 14px/1.5 ui-monospace, monospace;
}
</style>
