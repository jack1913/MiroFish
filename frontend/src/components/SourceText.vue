<template>
  <h3><FishMark :stance="stance" /> {{ source.author }}</h3>
  <p v-if="profession" class="note">{{ profession }}</p>
  <p class="note">{{ number }}, {{ kind }}</p>
  <p class="text">{{ source.text }}</p>
  <div class="links">
    <router-link v-if="simulationId && source.kind !== 'interview'" :to="{ name: 'SimulationRun', params: { simulationId }, hash: `#${number}`, state: { author: source.author, text: source.text } }">
      {{ $t('sources.show') }}
    </router-link>
    <button type="button" class="link" @click="$emit('close')">{{ $t('common.close') }}</button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import FishMark from './FishMark.vue'

const { t } = useI18n()

const props = defineProps({
  source: { type: Object, required: true },
  number: { type: String, required: true },
  stance: String,
  profession: String,
  simulationId: String
})

defineEmits(['close'])

const kind = computed(() => {
  const { kind, round, replies_to: name } = props.source
  if (kind === 'interview') return t('sources.interview')
  const what = kind === 'post' || !name ? t(`step3.kind_${kind}`) : t(`step3.to_${kind}`, { name })
  return `${what}, ${t('step3.roundShort', { round })}`
})
</script>

<style scoped>
h3 {
  font-size: 20px;
}

.note {
  margin-top: 4px;
  font-size: 16px;
}

.text {
  margin-top: 10px;
  white-space: pre-line;
}

.links {
  margin-top: 14px;
}
</style>
