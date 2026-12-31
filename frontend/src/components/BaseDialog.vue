<template>
  <dialog ref="dialog" :aria-label="label" @pointerdown="pressed = $event" @click="closeOutside" @close="$emit('close')">
    <slot />
  </dialog>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  label: String,
  // 正在填写时，点击外面不关闭
  locked: Boolean
})
defineEmits(['close'])

const dialog = ref(null)
const showModal = () => dialog.value.showModal()
const close = () => dialog.value.close()

// 内边距也属于 dialog 元素，因此比较坐标；在里面按下、在外面松开（选择文字）不算点击外面
let pressed = null
const isOutside = (event) => {
  const box = dialog.value.getBoundingClientRect()
  return event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom
}
const closeOutside = (event) => {
  if (!props.locked && event.target === dialog.value && pressed && isOutside(pressed) && isOutside(event)) close()
}

defineExpose({ showModal, close })
</script>
