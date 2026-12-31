<template>
  <details ref="menu" class="menu" @keydown.esc="close(true)">
    <summary>{{ label }}</summary>
    <!-- 选择后关闭 -->
    <ul @click="close(false)"><slot /></ul>
  </details>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

defineProps({ label: { type: String, required: true } })

const menu = ref(null)

const close = (returnFocus) => {
  menu.value.open = false
  if (returnFocus) menu.value.querySelector('summary').focus()
}

const closeOutside = (event) => {
  if (!menu.value.contains(event.target)) menu.value.open = false
}

onMounted(() => document.addEventListener('click', closeOutside))
onUnmounted(() => document.removeEventListener('click', closeOutside))
</script>

<style>
.menu {
  position: relative;
}

.menu > summary {
  padding: 8px 0;
  list-style: none;
  text-decoration: underline;
  text-decoration-thickness: 1px;
  text-underline-offset: 4px;
  white-space: nowrap;
  cursor: pointer;
}

.menu > summary::-webkit-details-marker {
  display: none;
}

.menu > ul {
  position: absolute;
  top: 44px;
  right: 0;
  z-index: 5;
  width: 280px;
  padding: 8px 18px;
  border: 2px solid var(--ink);
  border-radius: 8px;
  background: #FFF;
}

.menu > ul > li > :is(a, button, span) {
  display: block;
  width: 100%;
  padding: 9px 0;
  color: var(--ink);
}

.menu > ul > li > span {
  color: var(--slate);
}

.menu > ul > li > [aria-current] {
  font-weight: 700;
}
</style>
