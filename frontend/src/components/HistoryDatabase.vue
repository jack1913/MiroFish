<template>
  <ProblemNote v-if="failed" :title="$t('history.loadFailed')" />

  <!-- 还没有模拟：说明之后会发生什么 -->
  <template v-else-if="runs?.length === 0">
    <h2>{{ $t('home.nextTitle') }}</h2>
    <ol class="next">
      <li v-for="item in ['People', 'Discussion', 'Report', 'Talk']" :key="item">{{ $t(`home.next${item}Text`) }}</li>
    </ol>
  </template>

  <template v-else-if="runs">
    <h2>{{ $t('history.title') }}</h2>
    <div v-for="group in visibleGroups" :key="group.key" class="project">
      <h3>{{ group.question || $t('history.untitledSimulation') }}</h3>
      <p v-if="group.files" class="note">{{ group.files }}</p>
      <ul>
        <li v-for="item in group.runs" :key="item.simulation_id">
          <span>
            <template v-if="item.versions">{{ item.variant_name || $t('plan.original') }}<span class="note">{{ formatDate(item.created_at) }}</span></template>
            <template v-else>{{ formatDate(item.created_at) }}</template>
            <span v-if="item.unfinished" class="note">{{ $t('step3.round', { current: item.current_round, total: item.total_rounds }) }}</span>
          </span>
          <router-link :to="item.route">{{ $t(item.text) }}</router-link>
        </li>
      </ul>
      <p v-if="group.compare"><router-link :to="group.compare">{{ $t('history.compare') }}</router-link></p>
    </div>
    <button v-if="groups.length > visibleGroups.length" type="button" class="link all" @click="showAll = true">
      {{ $t('history.showAll', { count: runs.length }) }}
    </button>
  </template>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getSimulationHistory } from '../api/simulation'
import ProblemNote from './ProblemNote.vue'

const { locale } = useI18n()

const FIRST_VISIBLE = 3

const runs = ref(null) // null: 尚未读取
const failed = ref(false)
const showAll = ref(false)

// 每次模拟只有一个链接，通往它现在所处的步骤；其他步骤在页头中
const next = (item) => {
  const simulation = { params: { simulationId: item.simulation_id } }
  if (item.report_id && item.report_status === 'completed') return { route: { name: 'Report', params: { reportId: item.report_id } }, text: 'history.readReport' }
  if (item.report_id) return { route: { name: 'Report', params: { reportId: item.report_id } }, text: 'step4.finish' }
  if (item.current_round > 0) return { route: { name: 'SimulationRun', ...simulation }, text: 'step4.discussion' }
  return { route: { name: 'Simulation', ...simulation }, text: 'step3.choosePeople' }
}

// 同一项目中问题相同的模拟共用一个标题；同一组版本可以比较
const groups = computed(() => {
  const found = new Map()
  for (const item of runs.value) {
    const key = `${item.project_id} ${item.simulation_requirement}`
    if (!found.has(key)) {
      found.set(key, {
        key,
        question: item.simulation_requirement,
        files: (item.files || []).map(file => file.filename).join(', '),
        runs: []
      })
    }
    found.get(key).runs.push(item)
  }
  return [...found.values()].map(group => {
    const isVersion = (item) => Boolean(item.variant_of) || group.runs.some(other => other.variant_of === item.simulation_id)
    const version = group.runs.find(isVersion)
    return {
      ...group,
      runs: group.runs.map(item => ({
        ...item, ...next(item), versions: isVersion(item),
        unfinished: item.current_round > 0 && item.current_round < item.total_rounds && item.report_status !== 'completed'
      })),
      compare: version && { name: 'Compare', params: { simulationId: version.simulation_id }, query: { view: 'discussions' } }
    }
  })
})
const visibleGroups = computed(() => showAll.value ? groups.value : groups.value.slice(0, FIRST_VISIBLE))

const formatDate = (value) => new Date(value).toLocaleString(locale.value, {
  day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit'
})

onMounted(async () => {
  try {
    runs.value = (await getSimulationHistory(20)).data || []
  } catch (error) {
    console.error('Failed to load history:', error)
    failed.value = true
  }
})
</script>

<style scoped>
.next {
  margin-top: var(--s3);
  padding-left: 1.3em;
  list-style: decimal;
}

.next li {
  margin-top: 12px;
}

.project {
  margin-top: 32px;
}

.project + .project {
  margin-top: var(--s5);
}

.project h3 {
  display: -webkit-box;
  overflow: hidden;
  line-height: 1.3;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.project ul {
  margin-top: var(--s3);
}

.project li {
  display: flex;
  justify-content: space-between;
  gap: 2px 20px;
  padding: 11px 0;
  border-top: 1px solid var(--line);
}

.project li a {
  flex: none;
}

li .note {
  display: block;
}

.all {
  margin-top: var(--s4);
}
</style>
