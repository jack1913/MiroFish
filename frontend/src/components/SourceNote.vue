<template>
  <!-- 宽屏：在所在行的旁边；其他：对话框。这里的点击不属于正文 -->
  <aside v-if="beside && source" class="source" :style="{ top: `${top}px` }" aria-live="polite" @click.stop>
    <SourceText :source="source" :number="number" :stance="stances[source.author]" :profession="professions[source.author]" :simulationId="simulationId" @close="close" />
  </aside>
  <BaseDialog ref="dialog" :label="number" @click.stop>
    <SourceText v-if="source" :source="source" :number="number" :stance="stances[source.author]" :profession="professions[source.author]" :simulationId="simulationId" @close="dialog.close()" />
  </BaseDialog>
</template>

<script setup>
import { computed, ref } from 'vue'
import BaseDialog from './BaseDialog.vue'
import SourceText from './SourceText.vue'

const WIDE = 1180

const props = defineProps({
  sources: { type: Object, required: true }, // 编号 -> 发言
  stances: { type: Object, required: true }, // 名称 -> 态度
  professions: { type: Object, required: true }, // 名称 -> 职业
  simulationId: String
})

const dialog = ref(null)
const number = ref('')
const beside = ref(false)
const top = ref(0)
const source = computed(() => props.sources[number.value])
let button = null

const close = () => {
  button?.setAttribute('aria-expanded', 'false')
  button = null
  beside.value = false
}

/** 处理正文中编号的点击；正文由 v-html 生成，无法直接绑定事件 */
const open = (event) => {
  const clicked = event.target.closest('[data-source]')
  if (!clicked) return
  const again = clicked === button
  close()
  if (again) return
  number.value = clicked.dataset.source
  if (window.innerWidth <= WIDE) {
    dialog.value.showModal()
    return
  }
  button = clicked
  button.setAttribute('aria-expanded', 'true')
  top.value = clicked.getBoundingClientRect().top - event.currentTarget.getBoundingClientRect().top
  beside.value = true
}

defineExpose({ open })
</script>

<style scoped>
.source {
  position: absolute;
  right: 0;
  width: 270px;
  padding: 16px 18px 18px;
  border: 2px solid var(--ink);
  border-radius: 8px;
  background: #FFF;
  font-size: 18px;
  line-height: 1.42;
  overflow-wrap: anywhere;
}
</style>
