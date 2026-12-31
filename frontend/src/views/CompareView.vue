<template>
  <div class="compare-view">
    <header>
      <router-link class="brand" to="/">MIROFISH</router-link>
      <LanguageSwitcher />
    </header>
    <main class="wf">
      <div class="wf-body">
        <h1>{{ $t('compare.title') }}</h1>
        <p class="wf-muted">{{ $t('compare.text') }}</p>
        <p v-if="error" class="wf-problem" role="alert">{{ error }}</p>

        <template v-if="question">
          <h2>{{ question }}</h2>
          <p class="wf-muted">{{ $t('compare.pollText') }}</p>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">{{ $t('report.pollAnswer') }}</th>
                  <th v-for="version in versions" :key="version.simulation_id" scope="col">{{ label(version) }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in rows" :key="row.label">
                  <th scope="row">{{ row.label }}</th>
                  <td v-for="(cell, index) in row.cells" :key="index">{{ cell }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>

        <template v-if="discussed.length > 0">
          <h2>{{ $t('compare.themesTitle') }}</h2>
          <p class="wf-muted">{{ $t('compare.themesText') }}</p>
          <template v-if="themes">
            <p v-if="themes.outdated" class="wf-problem">{{ $t('compare.themesOutdated') }}</p>
            <GroupSelect v-model="group" :people="people" />
            <p v-if="themes.themes.length === 0">{{ $t('compare.themesNone') }}</p>
            <div v-else class="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">{{ $t('compare.objection') }}</th>
                    <th v-for="version in counted" :key="version.simulation_id" scope="col">{{ label(version) }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="theme in themes.themes" :key="theme.label">
                    <th scope="row">{{ theme.label }}</th>
                    <td v-for="version in counted" :key="version.simulation_id">
                      {{ $t('compare.people', {
                        count: new Set(said(theme, version).map(item => item.name)).size,
                        total: themes.speakers[version.simulation_id].filter(selected).length
                      }) }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <details v-for="theme in themes.themes" :key="theme.label">
              <summary>{{ $t('compare.whoSaid', { theme: theme.label }) }}</summary>
              <template v-for="version in counted" :key="version.simulation_id">
                <template v-if="said(theme, version).length">
                  <h3>{{ label(version) }}</h3>
                  <ul>
                    <li v-for="item in said(theme, version)" :key="item.number">
                      <strong>{{ item.name }}</strong>: {{ item.text }}
                    </li>
                  </ul>
                </template>
              </template>
            </details>
            <p v-if="themes.unsorted" class="wf-muted">{{ $t('compare.themesUnsorted', { count: themes.unsorted }) }}</p>
          </template>
          <p v-if="themesError" class="wf-problem" role="alert">{{ themesError }}</p>
          <div class="wf-actions">
            <button type="button" :class="themes ? 'wf-link' : 'wf-button'" :disabled="counting" @click="count">
              {{ $t(counting ? 'compare.counting' : themes ? 'compare.countAgain' : 'compare.count') }}
            </button>
          </div>
        </template>

        <section v-for="version in versions" :key="version.simulation_id">
          <h2>{{ label(version) }}</h2>
          <blockquote v-for="(post, index) in version.posts" :key="index">{{ post }}</blockquote>
          <p v-if="version.statistics">{{ $t('compare.statistics', version.statistics) }}</p>
          <p v-else class="wf-muted">{{ $t('compare.notStarted') }}</p>
          <template v-if="version.poll?.changes.length">
            <p>{{ $t('report.pollChanges') }}</p>
            <ul>
              <li v-for="change in version.poll.changes" :key="change.name">
                <strong>{{ change.name }}</strong>: {{ change.before }} → {{ change.after }}
                <p class="wf-muted">{{ change.reason }}</p>
              </li>
            </ul>
          </template>
          <div class="wf-actions">
            <router-link v-if="version.report_id" :to="{ name: 'Report', params: { reportId: version.report_id } }">
              {{ $t('compare.report') }}
            </router-link>
            <router-link v-if="version.statistics" :to="{ name: 'SimulationRun', params: { simulationId: version.simulation_id } }">
              {{ $t('step4.discussion') }}
            </router-link>
            <router-link v-else :to="{ name: 'Simulation', params: { simulationId: version.simulation_id } }">
              {{ $t('compare.prepare') }}
            </router-link>
          </div>
          <TokenUsage :simulationId="version.simulation_id" />
        </section>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { compareVersions, countThemes } from '../api/simulation'
import GroupSelect from '../components/GroupSelect.vue'
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
import TokenUsage from '../components/TokenUsage.vue'
import { inGroup } from '../utils/groups'

const props = defineProps({ simulationId: { type: String, required: true } })

const { t } = useI18n()
const versions = ref([])
const error = ref('')
const themes = ref(null)
const counting = ref(false)
const themesError = ref('')

const label = (version) => version.name || t('plan.original')

const discussed = computed(() => versions.value.filter(version => version.statistics))
const counted = computed(() => versions.value.filter(version => version.simulation_id in themes.value.speakers))

// 所有版本中的人物相同，名字也相同
const people = computed(() => [...new Map(
  versions.value.flatMap(version => version.people).map(person => [person.name, person])
).values()])
const group = ref('')
const selected = (name) => inGroup(people.value.find(person => person.name === name), group.value)
const said = (theme, version) => theme.versions[version.simulation_id].statements.filter(item => selected(item.name))

const count = async () => {
  counting.value = true
  themesError.value = ''
  try {
    const { data } = await countThemes(props.simulationId)
    themes.value = data
  } catch (err) {
    themesError.value = err.message
  } finally {
    counting.value = false
  }
}

const question = computed(() => versions.value.find(version => version.poll)?.poll.question)

// 只有问题和选项都相同的版本才能放在同一张表里
const rows = computed(() => {
  const reference = versions.value.find(version => version.poll)?.poll
  if (!reference) return []
  const names = JSON.stringify(reference.options.map(item => item.option))
  const comparable = (poll) => poll?.question === reference.question &&
    JSON.stringify(poll.options.map(item => item.option)) === names
  const row = (text, pick) => ({
    label: text,
    cells: versions.value.map(({ poll }) => comparable(poll) ? `${pick(poll).before} → ${pick(poll).after}` : '–')
  })
  return [
    ...reference.options.map((item, index) => row(item.option, poll => poll.options[index])),
    row(t('report.pollUnsure'), poll => poll.unsure),
    row(t('report.pollUnclear'), poll => poll.unclear)
  ]
})

onMounted(async () => {
  try {
    const { data } = await compareVersions(props.simulationId)
    versions.value = data.versions
    themes.value = data.themes
  } catch (err) {
    error.value = err.message
  }
})
</script>

<style scoped>
.compare-view {
  display: flex;
  flex-direction: column;
  height: 100vh;
  font-family: 'Space Grotesk', 'Noto Sans SC', system-ui, sans-serif;
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 60px;
  flex-shrink: 0;
  padding: 0 40px;
  border-bottom: 1px solid #D9D9D9;
}

.brand {
  color: inherit;
  font-family: 'JetBrains Mono', monospace;
  font-weight: 800;
  font-size: 1.2rem;
  letter-spacing: 1px;
  text-decoration: none;
}

main {
  flex: 1;
}

.scroll {
  overflow-x: auto;
  margin-top: 12px;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 9px 12px 9px 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

td {
  white-space: nowrap;
}

details {
  margin-top: 12px;
}

summary {
  width: fit-content;
  cursor: pointer;
}

section {
  margin-top: 36px;
  border-top: 2px solid var(--ink);
}

section h2 {
  margin-top: 16px;
}

blockquote {
  margin: 12px 0;
  padding-left: 16px;
  border-left: 3px solid var(--ink);
}

ul {
  margin: 8px 0;
  list-style: none;
}

li {
  padding: 8px 0;
}

@media (max-width: 860px) {
  header {
    padding: 0 20px;
  }
}
</style>
