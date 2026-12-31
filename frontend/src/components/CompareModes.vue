<template>
  <nav class="modes" :aria-label="$t('test.modes')">
    <router-link v-for="(text, view) in { ask: 'test.mode', discussions: 'plan.versionsMode' }" :key="view" replace
      :to="{ query: { view } }" :aria-current="current === view ? 'page' : undefined">{{ $t(text) }}</router-link>
  </nav>
</template>

<script setup>
defineProps({ current: { type: String, required: true } })
</script>
