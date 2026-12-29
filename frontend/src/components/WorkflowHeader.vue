<template>
  <header class="workflow-header">
    <router-link class="brand" to="/">MIROFISH</router-link>

    <ol>
      <li
        v-for="(name, index) in $tm('main.stepNames')"
        :key="index"
        :class="{ past: index + 1 < step, current: index + 1 === step }"
        :aria-current="index + 1 === step ? 'step' : undefined"
      >
        <span class="number">{{ index + 1 }}</span> <span class="name">{{ name }}</span>
      </li>
    </ol>

    <div class="tools">
      <button type="button" class="graph-toggle" :aria-pressed="graphVisible" @click="$emit('toggle-graph')">
        {{ graphVisible ? $t('main.hideGraph') : $t('main.showGraph') }}
      </button>
      <LanguageSwitcher />
    </div>
  </header>
</template>

<script setup>
import LanguageSwitcher from './LanguageSwitcher.vue'

defineProps({
  step: { type: Number, required: true },
  graphVisible: Boolean
})

defineEmits(['toggle-graph'])
</script>

<style scoped>
.workflow-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  height: 60px;
  flex-shrink: 0;
  padding: 0 40px;
  border-bottom: 1px solid #D9D9D9;
  background: #FFF;
  color: #000;
}

.brand {
  color: inherit;
  font-family: 'JetBrains Mono', monospace;
  font-weight: 800;
  font-size: 1.2rem;
  letter-spacing: 1px;
  text-decoration: none;
}

ol {
  display: flex;
  gap: 28px;
  height: 100%;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
  border-bottom: 3px solid transparent;
  color: #595959;
  white-space: nowrap;
}

li.past {
  color: #000;
}

li.current {
  border-color: #FF5722;
  color: #000;
  font-weight: 600;
}

.number {
  font-family: 'JetBrains Mono', monospace;
  font-weight: 700;
}

.tools {
  display: flex;
  align-items: center;
  gap: 18px;
}

.graph-toggle {
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-decoration: underline;
  text-underline-offset: 3px;
  white-space: nowrap;
  cursor: pointer;
}

:is(a, button):focus-visible {
  outline: 3px solid #FF5722;
  outline-offset: 2px;
}

@media (max-width: 1100px) {
  ol {
    gap: 14px;
  }

  li:not(.current) .name {
    display: none;
  }
}

@media (max-width: 860px) {
  .workflow-header {
    padding: 0 16px;
    gap: 12px;
  }

  li:not(.current),
  .graph-toggle {
    display: none;
  }
}
</style>
