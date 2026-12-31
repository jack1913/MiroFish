<template>
  <dialog ref="dialog" :aria-label="number" @click.self="dialog.close()">
    <template v-if="source">
      <p class="meta">
        <strong>{{ source.author }}</strong>
        <span class="wf-muted">
          {{ number }}, {{ source.kind === 'interview' ? $t('sources.interview') : $t(`sources.${source.kind}`, { round: source.round }) }}
        </span>
      </p>
      <p v-if="source.replies_to" class="wf-muted">{{ $t('sources.repliesTo', { name: source.replies_to }) }}</p>
      <p class="text">{{ source.text }}</p>
    </template>
    <button type="button" class="wf-link" @click="dialog.close()">{{ $t('sources.close') }}</button>
  </dialog>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  // 编号 -> 发言
  sources: { type: Object, required: true }
})

const dialog = ref(null)
const number = ref('')
const source = computed(() => props.sources[number.value])

/** 处理正文中编号的点击；正文由 v-html 生成，无法直接绑定事件 */
const open = (event) => {
  const clicked = event.target.closest('[data-source]')?.dataset.source
  if (!clicked) return
  number.value = clicked
  dialog.value.showModal()
}

defineExpose({ open })
</script>

<style scoped>
dialog {
  width: min(560px, calc(100vw - 32px));
  max-height: 80vh;
  margin: auto;
  padding: 24px;
  border: 2px solid var(--ink);
  color: inherit;
  overflow-wrap: anywhere;
}

dialog::backdrop {
  background: rgb(0 0 0 / 40%);
}

.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 12px;
}

.text {
  margin: 14px 0 20px;
  white-space: pre-line;
}
</style>
