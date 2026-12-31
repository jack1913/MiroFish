<template>
  <dialog ref="dialog" :aria-label="label" @click.self="close" @close="$emit('close')">
    <slot />
  </dialog>
</template>

<script setup>
import { ref } from 'vue'

defineProps({ label: String })
defineEmits(['close'])

const dialog = ref(null)
const showModal = () => dialog.value.showModal()
const close = () => dialog.value.close()

defineExpose({ showModal, close })
</script>
