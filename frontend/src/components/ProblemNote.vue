<template>
  <div class="problem" role="alert">
    <p><strong>{{ title }}</strong> <slot /></p>
    <p v-if="openTechnical && !plain"><button type="button" class="link" @click="openTechnical">{{ $t('header.technical') }}</button></p>
  </div>
</template>

<script setup>
import { inject } from 'vue'

defineProps({
  title: String,
  // 用户可以自己改正，不需要技术细节
  plain: Boolean
})

const openTechnical = inject('openTechnical', null)
</script>
