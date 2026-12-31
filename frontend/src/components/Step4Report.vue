<template>
  <div class="wf">
    <div class="wf-body">
      <div v-if="error" class="wf-problem" role="alert">
        <strong>{{ $t('step4.failed') }}</strong>
        {{ error }}
      </div>
      <p v-if="error && simulationId" class="wf-muted">{{ $t('step4.finishText') }}</p>
      <div v-if="error" class="wf-actions">
        <button v-if="simulationId" type="button" class="wf-button" :disabled="resuming" @click="finishReport">
          {{ $t('step4.finish') }}
        </button>
        <router-link v-if="simulationId" :to="{ name: 'SimulationRun', params: { simulationId } }">
          {{ $t('step4.discussion') }}
        </router-link>
        <router-link v-else to="/">{{ $t('step4.home') }}</router-link>
      </div>

      <template v-if="!outline && !error">
        <h1>{{ $t('step4.planning') }}</h1>
        <p class="wf-muted">{{ $t('step4.waitText') }}</p>
        <progress class="wf-progress"></progress>
      </template>

      <article v-if="outline">
        <h1>{{ outline.title }}</h1>
        <p class="lead">{{ outline.summary }}</p>

        <template v-if="!complete && !error">
          <progress class="wf-progress" :max="outline.sections.length" :value="writtenCount"></progress>
          <p class="wf-muted" role="status">
            {{ $t('step4.writing', { current: Math.min(writtenCount + 1, outline.sections.length), total: outline.sections.length }) }}
          </p>
        </template>

        <div v-if="complete" class="wf-actions">
          <router-link class="wf-button" :to="{ name: 'Interaction', params: { reportId } }">{{ $t('step4.talk') }}</router-link>
          <button type="button" class="wf-link" @click="download">{{ $t('step4.download') }}</button>
          <a v-if="simulationId" :href="exportUrl(simulationId)" download>{{ $t('step4.export') }}</a>
          <router-link v-if="hasVersions" :to="{ name: 'Compare', params: { simulationId } }">{{ $t('plan.compare') }}</router-link>
          <router-link v-if="simulationId" :to="{ name: 'SimulationRun', params: { simulationId } }">
            {{ $t('step4.discussion') }}
          </router-link>
        </div>

        <p v-if="complete" class="caution wf-muted">{{ $t('step4.caution') }} {{ $t('step4.exportHint') }}</p>

        <nav :aria-label="$t('step4.contents')">
          <h2>{{ $t('step4.contents') }}</h2>
          <ol>
            <li v-for="(section, index) in outline.sections" :key="index" :class="{ 'wf-muted': !sections[index + 1] }">
              <a v-if="sections[index + 1]" :href="`#section-${index + 1}`" @click.prevent="scrollTo(index + 1)">{{ section.title }}</a>
              <template v-else>{{ section.title }}</template>
            </li>
          </ol>
        </nav>

        <template v-for="(section, index) in outline.sections" :key="index">
          <section v-if="sections[index + 1]" :id="`section-${index + 1}`">
            <h2>{{ section.title }}</h2>
            <div class="wf-prose" v-html="renderSection(sections[index + 1])" @click="sourceDialog.open"></div>
            <details v-if="questions[index + 1]?.length" class="wf-muted">
              <summary>{{ $t('step4.questions', { count: questions[index + 1].length }) }}</summary>
              <ul>
                <li v-for="(question, i) in questions[index + 1]" :key="i">{{ question }}</li>
              </ul>
            </details>
          </section>
        </template>
      </article>

      <KnownResult v-if="simulationId && complete" :simulationId="simulationId" />
      <SourceDialog ref="sourceDialog" :sources="sources" />
      <TokenUsage v-if="simulationId" :simulationId="simulationId" />
      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { generateReport, getAgentLog, getReport, getReportSources } from '../api/report'
import { compareVersions, exportUrl } from '../api/simulation'
import { renderMarkdown } from '../utils/markdown'
import KnownResult from './KnownResult.vue'
import SourceDialog from './SourceDialog.vue'
import TechnicalLog from './TechnicalLog.vue'
import TokenUsage from './TokenUsage.vue'

const { t } = useI18n()

const props = defineProps({
  reportId: String,
  simulationId: String,
  systemLogs: Array
})

const emit = defineEmits(['add-log'])

const POLL_INTERVAL_MS = 3000
const MAX_FAILED_REQUESTS = 5

const outline = ref(null)
const sections = ref({})
const questions = ref({})
const sources = ref({})
const sourceDialog = ref(null)
const complete = ref(false)
const error = ref('')

let nextLine = 0
let failedRequests = 0
let timer = null
let active = true

const hasVersions = ref(false)
watch(() => props.simulationId, async (simulationId) => {
  if (!simulationId) return
  try {
    const { data } = await compareVersions(simulationId)
    hasVersions.value = data.versions.length > 1
  } catch (err) {
    emit('add-log', err.message)
  }
}, { immediate: true })

const writtenCount = computed(() => Object.keys(sections.value).length)

// 章节标题已单独显示
const renderSection = (content) => renderMarkdown(
  content.replace(/^\s*##\s+.+\n+/, ''), { sources: sources.value })

const applyLog = (log) => {
  const { action, details = {}, section_index: index } = log
  if (details.message) emit('add-log', details.message)
  if (action === 'planning_complete' && details.outline) outline.value = details.outline
  if (action === 'section_complete' && details.content) sections.value[index] = details.content
  if (action === 'report_complete') complete.value = true
  // 继续之后，之前的错误不再有效
  if (action === 'report_resumed') {
    error.value = ''
    if (details.from_the_beginning) {
      outline.value = null
      sections.value = {}
      questions.value = {}
    }
  }
  if (action === 'error') error.value = details.error || t('common.unknownError')
  if (action === 'tool_call') {
    const question = details.parameters?.interview_topic || details.parameters?.query
    if (question) questions.value[index] = [...(questions.value[index] || []), question]
  }
}

const poll = async () => {
  try {
    const { data } = await getAgentLog(props.reportId, nextLine)
    data.logs.forEach(applyLog)
    if (data.logs.some(log => log.action === 'section_complete')) {
      sources.value = (await getReportSources(props.reportId)).data
    }
    nextLine = data.from_line + data.logs.length

    // 没有任何日志：报告可能不存在，此时请求会失败
    if (nextLine === 0) await getReport(props.reportId)
    failedRequests = 0
  } catch (err) {
    // 报告刚开始生成时文件可能还不存在
    // 服务器重启期间（无响应或网关错误）继续等待
    const unavailable = !err.response || [502, 503, 504].includes(err.response.status)
    if (!unavailable) failedRequests += 1
    if (failedRequests >= MAX_FAILED_REQUESTS) error.value = err.message
  }
  if (active && !complete.value && !error.value) timer = setTimeout(poll, POLL_INTERVAL_MS)
}

const resuming = ref(false)
const finishReport = async () => {
  resuming.value = true
  try {
    await generateReport({ simulation_id: props.simulationId, resume_report_id: props.reportId })
    error.value = ''
    failedRequests = 0
    timer = setTimeout(poll, POLL_INTERVAL_MS)
  } catch (err) {
    error.value = err.message
  } finally {
    resuming.value = false
  }
}

const scrollTo = (index) => document.getElementById(`section-${index}`).scrollIntoView({ behavior: 'smooth' })

const download = () => {
  const text = [
    `# ${outline.value.title}`,
    `> ${outline.value.summary}`,
    ...outline.value.sections.map((section, index) =>
      `## ${section.title}\n\n${(sections.value[index + 1] || '').replace(/^\s*##\s+.+\n+/, '')}`)
  ].join('\n\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }))
  link.download = `${props.reportId}.md`
  link.click()
  URL.revokeObjectURL(link.href)
}

onMounted(poll)

onUnmounted(() => {
  active = false
  clearTimeout(timer)
})
</script>

<style scoped>
.wf-actions + article {
  margin-top: 40px;
}

.lead {
  font-size: 1.15rem;
}

.caution {
  margin-top: 24px;
  padding: 14px 16px;
  border: 2px solid var(--line);
}

nav ol {
  padding-left: 1.4em;
}

nav li {
  padding: 3px 0;
}

nav a {
  color: inherit;
  text-underline-offset: 3px;
}

section {
  margin-top: 48px;
  scroll-margin-top: 20px;
}

section > h2 {
  font-size: 1.5rem;
  line-height: 1.3;
}

section details {
  margin-top: 20px;
}

section summary {
  width: fit-content;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 3px;
}

section details ul {
  max-width: 42em;
  padding: 8px 0 0 1.2em;
}

section details li + li {
  margin-top: 6px;
}
</style>
