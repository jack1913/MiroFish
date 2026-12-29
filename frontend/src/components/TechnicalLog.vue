<template>
  <details class="technical-log">
    <summary>{{ $t('main.technicalLog') }}</summary>
    <ol>
      <li v-for="(log, index) in logs" :key="index"><time>{{ log.time }}</time> {{ log.msg }}</li>
    </ol>
  </details>
</template>

<script setup>
defineProps({
  logs: { type: Array, default: () => [] }
})
</script>

<style scoped>
.technical-log {
  margin-top: 40px;
  padding-top: 16px;
  border-top: 1px solid #D9D9D9;
  color: #595959;
}

summary {
  width: fit-content;
  cursor: pointer;
}

ol {
  max-height: 260px;
  margin-top: 10px;
  overflow-y: auto;
  list-style: none;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.8rem;
  overflow-wrap: anywhere;
}
</style>
