<template>
  <header class="top">
    <BrandLink />

    <nav class="steps" :aria-label="$t('header.steps')">
      <component
        :is="item.to ? 'router-link' : 'span'"
        v-for="item in steps"
        :key="item.number"
        :to="item.to"
        :aria-current="item.number === step ? 'step' : undefined"
      >{{ item.number }} {{ item.name }}</component>
    </nav>
    <router-link v-if="compareRoute" class="compare" :to="compareRoute" :aria-current="step === 0 ? 'page' : undefined">
      {{ $t('header.compare') }}
    </router-link>

    <DropMenu class="phone-steps" :label="step === 0 ? $t('header.comparing') : $t('header.stepOf', { step })">
      <li v-for="item in steps" :key="item.number">
        <component :is="item.to ? 'router-link' : 'span'" :to="item.to" :aria-current="item.number === step ? 'step' : undefined">
          {{ item.number }}. {{ item.name }}
        </component>
      </li>
      <li v-if="compareRoute"><router-link :to="compareRoute">{{ $t('header.compare') }}</router-link></li>
    </DropMenu>

    <DropMenu :label="$t('header.more')">
      <li v-if="run.graphId"><button type="button" class="link" @click="$emit('open-graph')">{{ $t('header.graph') }}</button></li>
      <li><button type="button" class="link" @click="$emit('open-technical')">{{ $t('header.technical') }}</button></li>
      <li v-if="run.peopleAvailable">
        <button type="button" class="link" @click="$emit('close-people')">{{ $t('header.closePeople') }}</button>
      </li>
      <LanguageOptions />
    </DropMenu>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { run } from '../store/run'
import BrandLink from './BrandLink.vue'
import DropMenu from './DropMenu.vue'
import LanguageOptions from './LanguageOptions.vue'

const { tm, rt } = useI18n()

// 0 表示比较页面，它不属于五个步骤
const props = defineProps({ step: { type: Number, required: true } })

defineEmits(['open-graph', 'open-technical', 'close-people'])

const compareRoute = computed(() => run.peopleReady && {
  name: 'Compare', params: { simulationId: run.simulationId }
})

// 到达过的步骤是链接
const steps = computed(() => {
  const simulation = run.simulationId && { simulationId: run.simulationId }
  const routes = [
    run.projectId && { name: 'Process', params: { projectId: run.projectId } },
    simulation && { name: 'Simulation', params: simulation },
    simulation && (run.talked || props.step === 3) && { name: 'SimulationRun', params: simulation },
    run.reportId && { name: 'Report', params: { reportId: run.reportId } },
    run.reportId && run.reportCompleted && { name: 'Interaction', params: { reportId: run.reportId } }
  ]
  return tm('main.stepNames').map((name, index) => ({ number: index + 1, name: rt(name), to: routes[index] || undefined }))
})
</script>

<style scoped>
.top {
  display: flex;
  align-items: center;
  gap: 40px;
  max-width: 1240px;
  height: 76px;
  margin: 0 auto;
  padding: 0 40px;
  font-size: 18px;
}

.steps {
  display: flex;
  gap: 26px;
  margin-left: auto;
}

.steps > * {
  padding: 6px 0 3px;
  border-bottom: 3px solid transparent;
  color: var(--slate);
  text-decoration: none;
  white-space: nowrap;
}

.steps > a {
  color: var(--text);
}

.steps > a:hover {
  text-decoration: underline;
}

.compare {
  color: var(--text);
  white-space: nowrap;
}

.steps > [aria-current],
.compare[aria-current] {
  padding: 6px 0 3px;
  border-bottom: 3px solid var(--ink);
  color: var(--ink);
  font-weight: 700;
  text-decoration: none;
}

.phone-steps {
  display: none;
  margin-left: auto;
}

@media (max-width: 1080px) {
  .steps,
  .compare {
    display: none;
  }

  .phone-steps {
    display: block;
  }
}

@media (max-width: 900px) {
  .top {
    gap: 18px;
    height: 64px;
    padding: 0 20px;
  }
}
</style>
