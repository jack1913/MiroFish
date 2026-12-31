<template>
  <WorkflowPage :step="4">
    <main class="report">
      <section class="opening">
        <h1>{{ outline?.title || $t(error ? 'step4.failedTitle' : 'step4.planning') }}</h1>
        <p v-if="outline" class="lead">{{ outline.summary }}</p>

        <template v-if="error">
          <ProblemNote :title="$t('step4.failed')">{{ error }}</ProblemNote>
          <template v-if="simulationId">
            <div class="action">
              <button type="button" class="go" :disabled="resuming" @click="finishReport">{{ $t('step4.finish') }}</button>
              <p class="note">{{ $t('step4.finishText') }}</p>
            </div>
            <div class="links"><router-link :to="discussionRoute">{{ $t('step4.discussion') }}</router-link></div>
          </template>
          <div v-else class="links"><router-link to="/">{{ $t('step4.home') }}</router-link></div>
        </template>

        <template v-else-if="!complete">
          <p v-if="!outline" class="sentence">{{ $t('step4.waitText') }}</p>
          <progress v-if="!outline"></progress>
          <progress v-else :max="outline.sections.length" :value="writtenCount"></progress>
          <p v-if="outline" class="note" role="status">
            {{ $t('step4.writing', { current: Math.min(writtenCount + 1, outline.sections.length), total: outline.sections.length }) }}
          </p>
        </template>

        <template v-else>
          <p v-if="participantCount" class="note caution">{{ $t('step4.caution', { n: participantCount }, participantCount) }}
            {{ Object.keys(sources).length ? $t('step4.numbers') : '' }}</p>
          <div class="links">
            <button type="button" class="link" @click="downloads.showModal()">{{ $t('step4.download') }}</button>
            <router-link :to="talkRoute">{{ $t('step4.talk') }}</router-link>
            <router-link v-if="simulationId" :to="compareRoute">{{ $t('step4.compare') }}</router-link>
          </div>
        </template>
      </section>

      <section v-if="complete && voices.length > 1" class="voices">
        <h2>{{ $t('step4.voices') }}</h2>
        <blockquote v-for="voice in voices" :key="voice.author">
          <footer>
            <FishMark :stance="stances[voice.author]" />
            <span><b>{{ voice.author }}</b><br />{{ about(voice.author) }}</span>
          </footer>
          <ShortText :text="voice.text" :lines="5" />
        </blockquote>
      </section>

      <div v-if="outline && writtenCount" class="reading">
        <details class="toc" :open="wide">
          <summary>{{ $t('step4.contents') }}</summary>
          <ol :aria-label="$t('step4.contents')">
            <li v-for="(section, index) in outline.sections" :key="index">
              <a v-if="sections[index + 1]" :href="`#section-${index + 1}`" :aria-current="current === index + 1 ? 'true' : undefined"
                @click.prevent="scrollTo(index + 1)">{{ section.title }}</a>
              <span v-else class="note">{{ section.title }}</span>
            </li>
          </ol>
        </details>

        <article @click="openSource">
          <template v-for="(section, index) in outline.sections" :key="index">
            <section v-if="sections[index + 1]" :id="`section-${index + 1}`">
              <h2>{{ section.title }}</h2>
              <div class="prose" v-html="rendered[index + 1]"></div>
              <details v-if="questions[index + 1]?.length" class="searched">
                <summary>{{ $t('step4.questions') }}</summary>
                <ul class="note"><li v-for="(question, i) in questions[index + 1]" :key="i">{{ question }}</li></ul>
              </details>
            </section>
          </template>

          <section v-if="complete && simulationId" class="next">
            <h2>{{ $t('step4.next') }}</h2>
            <p><router-link class="go" :to="talkRoute">{{ $t('step4.talk') }}</router-link></p>
            <p v-if="lastQuestion">{{ $t('step4.lastSurvey') }} <router-link :to="{ ...talkRoute, query: { view: 'all' } }">{{ lastQuestion }}</router-link></p>
            <p><router-link :to="{ ...compareRoute, query: { view: 'ask' } }">{{ $t('step4.compareLong') }}</router-link></p>
            <KnownResult :simulationId="simulationId" />
          </section>

          <SourceNote ref="sourceNote" :sources="sources" :stances="stances" :professions="professions" :simulationId="simulationId" />
        </article>
      </div>

      <BaseDialog ref="downloads" :label="$t('step4.download')">
        <h2>{{ $t('step4.download') }}</h2>
        <p><button type="button" class="link" @click="download">{{ $t('step4.downloadReport') }}</button></p>
        <template v-if="simulationId">
          <p><a :href="exportUrl(simulationId)" download>{{ $t('step4.export') }}</a></p>
          <p class="note">{{ $t('step4.exportHint') }}</p>
        </template>
        <div class="links"><button type="button" class="link" @click="downloads.close()">{{ $t('common.close') }}</button></div>
      </BaseDialog>
    </main>
  </WorkflowPage>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { generateReport, getAgentLog, getReport, getReportSources } from '../api/report'
import { exportUrl, getLastSurvey, getSimulationConfig, getSimulationProfilesRealtime } from '../api/simulation'
import BaseDialog from '../components/BaseDialog.vue'
import FishMark from '../components/FishMark.vue'
import KnownResult from '../components/KnownResult.vue'
import ProblemNote from '../components/ProblemNote.vue'
import ShortText from '../components/ShortText.vue'
import SourceNote from '../components/SourceNote.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { addLog } from '../store/log'
import { loadRun } from '../store/run'
import { renderMarkdown } from '../utils/markdown'

const { t } = useI18n()

const props = defineProps({ reportId: { type: String, required: true } })

const POLL_INTERVAL_MS = 3000
const MAX_FAILED_REQUESTS = 5
const VOICES = 3

const simulationId = ref(null)
const stances = ref({}) // 名称 -> 态度
const professions = ref({}) // 名称 -> 职业
const participantCount = ref(0)
const lastQuestion = ref('')

const outline = ref(null)
const sections = ref({})
const questions = ref({})
const sources = ref({})
const complete = ref(false)
const error = ref('')
const resuming = ref(false)
const current = ref(1)
const wide = window.innerWidth > 900

const sourceNote = ref(null)
const downloads = ref(null)

let nextLine = 0
let failedRequests = 0
let timer = null
let active = true

const talkRoute = computed(() => ({ name: 'Interaction', params: { reportId: props.reportId } }))
const compareRoute = computed(() => ({ name: 'Compare', params: { simulationId: simulationId.value } }))
const discussionRoute = computed(() => ({ name: 'SimulationRun', params: { simulationId: simulationId.value } }))

const writtenCount = computed(() => Object.keys(sections.value).length)

// 章节标题已单独显示
const withoutTitle = (content) => content.replace(/^\s*##\s+.+\n+/, '')
const rendered = computed(() => Object.fromEntries(Object.entries(sections.value).map(([index, content]) =>
  [index, renderMarkdown(withoutTitle(content), { headingOffset: 0, sources: sources.value, stances: stances.value })])))

const about = (author) => [
  professions.value[author],
  stances.value[author] && t('step5.startedAs', { stance: t(`step2.stance_${stances.value[author]}`) })
].filter(Boolean).join(', ')

// 报告引用最多的人，以及每个人被引用最多的一句话
const voices = computed(() => {
  const cited = {}
  for (const [group] of Object.values(sections.value).join('\n').matchAll(/\[(?:[PI]\d+(?:, )?)+\]/g)) {
    for (const [number] of group.matchAll(/[PI]\d+/g)) cited[number] = (cited[number] || 0) + 1
  }
  const byAuthor = {}
  for (const [number, count] of Object.entries(cited)) {
    const source = sources.value[number]
    if (!source) continue
    const person = byAuthor[source.author] ||= { author: source.author, total: 0, most: 0 }
    person.total += count
    if (count > person.most) Object.assign(person, { most: count, text: source.text })
  }
  const people = Object.values(byAuthor).sort((a, b) => b.total - a.total)
  const first = people.slice(0, VOICES)
  // 反对者被引用却不在前三名时占最后一个位置
  const isAgainst = (person) => stances.value[person.author] === 'opposing'
  const against = people.find(isAgainst)
  return !against || first.some(isAgainst) ? first : [...first.slice(0, VOICES - 1), against]
})

const applyLog = (log) => {
  const { action, details = {}, section_index: index } = log
  addLog(details.message)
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
    if (data.logs.some(log => log.action === 'section_complete')) {
      sources.value = (await getReportSources(props.reportId)).data
    }
    data.logs.forEach(applyLog)
    nextLine = data.from_line + data.logs.length

    // 没有任何日志：报告可能不存在，此时请求会失败
    if (nextLine === 0) await getReport(props.reportId)
    failedRequests = 0
    if (active && complete.value && simulationId.value) loadRun(simulationId.value)
  } catch (err) {
    // 报告刚开始生成时文件可能还不存在
    // 服务器重启期间（无响应或网关错误）继续等待
    const unavailable = !err.response || [502, 503, 504].includes(err.response.status)
    if (!unavailable) failedRequests += 1
    if (failedRequests >= MAX_FAILED_REQUESTS) error.value = err.message
  }
  if (active && !complete.value && !error.value) timer = setTimeout(poll, POLL_INTERVAL_MS)
}

const finishReport = async () => {
  resuming.value = true
  try {
    await generateReport({ simulation_id: simulationId.value, resume_report_id: props.reportId })
    error.value = ''
    failedRequests = 0
    timer = setTimeout(poll, POLL_INTERVAL_MS)
  } catch (err) {
    error.value = err.message
  } finally {
    resuming.value = false
  }
}

const loadContext = async () => {
  try {
    const { data } = await getReport(props.reportId)
    if (!active) return
    simulationId.value = data.simulation_id
    loadRun(simulationId.value)
    const [config, survey, profiles] = await Promise.all([
      getSimulationConfig(simulationId.value),
      getLastSurvey(simulationId.value),
      getSimulationProfilesRealtime(simulationId.value)
    ])
    const agents = config.data.agent_configs.filter(agent => !agent.excluded)
    participantCount.value = agents.length
    stances.value = Object.fromEntries(agents.map(agent => [agent.entity_name, agent.stance]))
    professions.value = Object.fromEntries(agents.map(agent => [agent.entity_name, profiles.data.profiles[agent.agent_id]?.profession]))
    lastQuestion.value = survey.data.survey?.question || ''
  } catch (err) {
    addLog(t('log.getReportInfoFailed', { error: err.message }))
  }
}

// 正文下方的链接会离开页面，此时 sourceNote 已不存在
const openSource = (event) => {
  if (event.target.closest('[data-source]')) sourceNote.value.open(event)
}

const sectionElement = (index) => document.getElementById(`section-${index}`)
const scrollTo = (index) => sectionElement(index).scrollIntoView({ behavior: 'smooth' })

const markCurrent = () => {
  const passed = Object.keys(sections.value).filter(index => sectionElement(index)?.getBoundingClientRect().top < 160)
  current.value = Number(passed.at(-1) || 1)
}

const download = () => {
  const text = [
    `# ${outline.value.title}`,
    `> ${outline.value.summary}`,
    participantCount.value && t('step4.caution', { n: participantCount.value }, participantCount.value),
    ...outline.value.sections.map((section, index) =>
      `## ${section.title}\n\n${withoutTitle(sections.value[index + 1] || '')}`)
  ].filter(Boolean).join('\n\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }))
  link.download = `${props.reportId}.md`
  link.click()
  URL.revokeObjectURL(link.href)
}

onMounted(() => {
  window.addEventListener('scroll', markCurrent, { passive: true })
  loadContext()
  poll()
})

onUnmounted(() => {
  active = false
  clearTimeout(timer)
  window.removeEventListener('scroll', markCurrent)
})
</script>

<style>
.report {
  max-width: 1240px;
  margin: 0 auto;
  padding: 48px 40px 96px;
}

.report h1 {
  font-size: 48px;
}

.report .opening {
  max-width: 860px;
}

.report .lead {
  margin-top: var(--s4);
  font-size: 24px;
  line-height: 1.42;
  text-wrap: pretty;
}

.report .caution {
  margin-top: var(--s4);
}

.voices {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 28px 48px;
  margin-top: var(--s6);
}

.voices h2 {
  grid-column: 1 / -1;
  font-size: 26px;
}

.voices footer {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 10px;
  font-size: 18px;
}

.voices footer .fish {
  margin-top: 5px;
}

.voices b {
  color: var(--ink);
}

.reading {
  display: grid;
  grid-template-columns: 210px minmax(0, 620px);
  gap: 50px;
  align-items: start;
  margin-top: 72px;
}

.toc {
  position: sticky;
  top: 32px;
}

.toc summary {
  color: var(--fish);
  cursor: pointer;
}

.toc li {
  margin-top: 12px;
  line-height: 1.3;
}

.toc a {
  color: var(--text);
  text-decoration: none;
}

.toc a:hover {
  text-decoration: underline;
}

.toc a[aria-current] {
  color: var(--ink);
  font-weight: 700;
}

/* 打开的原文显示在正文右侧的空白处 */
.reading > article {
  position: relative;
  width: 100%;
}

.reading section {
  max-width: 620px;
  scroll-margin-top: 24px;
}

.reading section + section {
  margin-top: 72px;
}

.reading h2 {
  margin-bottom: var(--s4);
  font-size: 34px;
}

.reading .prose {
  font-size: 20px;
}

.reading .prose :is(h2, h3, h4, h5, h6) {
  margin: var(--s5) 0 0;
  font-size: 22px;
}

.reading .prose :is(h2, h3, h4, h5, h6) + * {
  margin-top: 8px;
}

.reading .prose blockquote {
  margin: 28px 0;
  padding-left: 54px;
  border: 0;
}

.prose .spoken {
  position: relative;
}

.prose .spoken > .fish {
  position: absolute;
  top: 7px;
  left: 0;
}

.prose blockquote.spoken p {
  color: var(--ink);
  font-size: 23px;
  line-height: 1.4;
}

.prose blockquote footer {
  margin-top: 8px;
  font-size: 18px;
}

.src {
  padding: 0 1px;
  border: 0;
  border-radius: 3px;
  background: none;
  color: var(--fish);
  font-size: 17px;
  line-height: inherit;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.src:hover,
.src[aria-expanded='true'] {
  background: var(--ink);
  color: #FFF;
}

.searched {
  margin-top: 32px;
}

.searched summary {
  width: fit-content;
  color: var(--fish);
  text-decoration: underline;
  text-underline-offset: 4px;
  cursor: pointer;
}

.searched li {
  margin-top: 8px;
}

.next p,
.next > details {
  margin-top: var(--s3);
}

@media (min-width: 1181px) {
  .reading {
    grid-template-columns: 210px minmax(0, 940px);
  }
}

@media (min-width: 901px) {
  .toc summary {
    display: none;
  }
}

@media (max-width: 900px) {
  .report {
    padding: 16px 20px 56px;
  }

  .report h1 {
    font-size: 36px;
  }

  .report .lead {
    font-size: 22px;
  }

  .voices {
    grid-template-columns: minmax(0, 1fr);
    gap: 32px;
  }

  .reading {
    display: block;
    margin-top: 44px;
  }

  .reading h2 {
    font-size: 28px;
  }

  .toc {
    position: static;
    margin-bottom: var(--s5);
  }

  .toc a {
    display: block;
    padding: 5px 0;
  }

  .reading .prose blockquote {
    margin: 24px 0;
    padding-left: 46px;
  }

  .src {
    padding: 3px 4px;
  }
}
</style>
