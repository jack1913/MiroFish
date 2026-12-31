<template>
  <div class="short-text">
    <div ref="body" :class="{ cut: !open }" :style="{ '--lines': lines }">
      <!-- html 由 renderMarkdown 生成，已转义 -->
      <div v-if="html" class="prose" v-html="html"></div>
      <p v-else>{{ text }}</p>
    </div>
    <button v-if="tooLong" type="button" class="link" @click="open = !open">
      {{ $t(open ? 'common.showLess' : 'common.readAll') }}
    </button>
  </div>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  text: String,
  html: String,
  lines: { type: Number, default: 3 }
})

const body = ref(null)
const open = ref(false)
const tooLong = ref(false)

// 文字放得下时不显示按钮
const measure = () => {
  if (!open.value) tooLong.value = body.value.scrollHeight > body.value.clientHeight + 2
}

const observer = new ResizeObserver(measure)
onMounted(() => observer.observe(body.value))
onUnmounted(() => observer.disconnect())
watch(() => props.text ?? props.html, () => nextTick(measure))
</script>

<style scoped>
.cut {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: var(--lines);
  line-clamp: var(--lines);
}

p {
  white-space: pre-line;
}

.link {
  margin-top: 4px;
}
</style>
