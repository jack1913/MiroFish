<template>
  <section v-if="projects.length > 0 || failed" class="history">
    <h2>{{ $t('history.title') }}</h2>
    <p v-if="failed">{{ $t('history.loadFailed') }}</p>

    <ul>
      <li v-for="project in visibleProjects" :key="project.simulation_id">
        <div class="summary">
          <router-link class="question" :to="mainRoute(project)">
            {{ project.simulation_requirement || $t('history.untitledSimulation') }}
          </router-link>
          <span class="details">
            <span>{{ formatDate(project.created_at) }}</span>
            <span>{{ formatStatus(project) }}</span>
            <span v-if="project.files?.length">{{ project.files.map(file => file.filename).join(', ') }}</span>
          </span>
        </div>
        <nav :aria-label="$t('history.open')">
          <router-link v-if="project.report_id" :to="{ name: 'Report', params: { reportId: project.report_id } }">
            {{ $t('history.report') }}
          </router-link>
          <router-link v-if="project.current_round > 0" :to="{ name: 'SimulationRun', params: { simulationId: project.simulation_id } }">
            {{ $t('history.discussion') }}
          </router-link>
          <router-link :to="{ name: 'Simulation', params: { simulationId: project.simulation_id } }">
            {{ $t('history.people') }}
          </router-link>
          <router-link v-if="project.project_id" :to="{ name: 'Process', params: { projectId: project.project_id } }">
            {{ $t('history.graph') }}
          </router-link>
        </nav>
      </li>
    </ul>

    <button v-if="projects.length > visibleProjects.length" type="button" @click="showAll = true">
      {{ $t('history.showAll', { count: projects.length }) }}
    </button>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getSimulationHistory } from '../api/simulation'

const { t, locale } = useI18n()

const FIRST_VISIBLE = 5

const projects = ref([])
const failed = ref(false)
const showAll = ref(false)

const visibleProjects = computed(() =>
  showAll.value ? projects.value : projects.value.slice(0, FIRST_VISIBLE)
)

const mainRoute = (project) => project.report_id
  ? { name: 'Report', params: { reportId: project.report_id } }
  : { name: 'Simulation', params: { simulationId: project.simulation_id } }

const formatDate = (value) => new Date(value).toLocaleString(locale.value, {
  dateStyle: 'medium',
  timeStyle: 'short'
})

const formatStatus = (project) => {
  if (project.report_status === 'completed') return t('history.reportReady')
  const current = project.current_round || 0
  const total = project.total_rounds || 0
  if (current === 0 || total === 0) return t('history.notStarted')
  return t('history.roundsProgress', { current, total })
}

onMounted(async () => {
  try {
    const response = await getSimulationHistory(20)
    projects.value = response.data || []
  } catch (error) {
    console.error('Failed to load history:', error)
    failed.value = true
  }
})
</script>

<style scoped>
.history {
  margin-top: 48px;
  padding-top: 32px;
  border-top: 2px solid #000;
}

h2 {
  margin-bottom: 8px;
  font-size: 1.25rem;
  font-weight: 600;
}

ul {
  list-style: none;
}

li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px 40px;
  align-items: center;
  padding: 14px 0;
  border-bottom: 1px solid #D9D9D9;
}

.question {
  display: -webkit-box;
  overflow: hidden;
  color: inherit;
  font-weight: 500;
  text-decoration: none;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.question:hover {
  text-decoration: underline;
}

.details {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 20px;
  color: #595959;
  font-size: 0.9rem;
  overflow-wrap: anywhere;
}

nav {
  display: flex;
  gap: 18px;
}

nav a {
  color: inherit;
  text-underline-offset: 3px;
}

button {
  margin-top: 16px;
  padding: 8px 16px;
  border: 2px solid #000;
  background: #FFF;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

button:hover {
  background: #000;
  color: #FFF;
}

:is(a, button):focus-visible {
  outline: 3px solid #FF5722;
  outline-offset: 2px;
}

@media (max-width: 860px) {
  li {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
