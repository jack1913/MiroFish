<template>
  <WorkflowPage :step="3">
    <main class="page">
      <section class="you">
        <div v-if="phase !== 'loading'" class="stay">
          <h1>{{ $t(`step3.title_${phase}`) }}</h1>
          <ProblemNote v-if="error" :title="$t('step3.failed')">{{ error }}</ProblemNote>
          <p v-else-if="phase === 'finished' && statements.length" class="sentence">{{ summary }}</p>
          <p v-else class="sentence">{{ $t(`step3.text_${phase}`) }}</p>

          <template v-if="phase === 'running' || phase === 'saving'">
            <progress max="100" :value="phase === 'saving' ? undefined : percent"></progress>
            <p v-if="phase === 'running'" class="note" role="status">
              {{ $t('step3.round', { current: currentRound, total: status.total_rounds || '–' }) }}
            </p>
          </template>

          <p v-if="phase === 'finished' && status.token_limit_reached" class="problem">
            <strong>{{ $t('step3.limitTitle') }}</strong>
            {{ $t('step3.limitText', { current: currentRound, total: status.total_rounds }) }}
          </p>
          <p v-if="manyFailedTurns" class="problem" role="alert">
            <strong>{{ $t('step3.failedTurnsTitle') }}</strong>
            {{ $t('step3.failedTurnsText', { failed: status.failed_turns, total: status.turns, error: status.last_turn_error }) }}
          </p>

          <div v-if="['finished', 'failed', 'idle'].includes(phase)" class="action">
            <router-link v-if="phase === 'finished' && reportId" class="go" :to="{ name: 'Report', params: { reportId } }">{{ $t('step3.openReport') }}</router-link>
            <button v-else-if="phase === 'finished' && !reportInProgress" type="button" class="go" :disabled="creatingReport" @click="createReport">
              {{ $t(creatingReport ? 'step3.creatingReport' : 'step3.createReport') }}
            </button>
            <button v-else-if="phase === 'failed' && canContinue" type="button" class="go" :disabled="resuming" @click="resume">{{ $t(continueText) }}</button>
            <router-link v-else-if="phase !== 'finished'" class="go" :to="{ name: 'Simulation', params: { simulationId } }">{{ $t('step3.choosePeople') }}</router-link>
          </div>

          <!-- 每个人的发言 -->
          <div v-if="authors.length > MANY_AUTHORS" class="who">
            <label class="field">
              <span>{{ $t('step3.author') }}</span>
              <select v-model="author">
                <option value="">{{ $t('step3.everyone') }} ({{ statements.length }})</option>
                <option v-for="item in authors" :key="item.name" :value="item.name">{{ item.name }} ({{ item.count }})</option>
              </select>
            </label>
          </div>
          <div v-else-if="authors.length > 1" class="who" role="group" :aria-label="$t('step3.author')">
            <h2>{{ $t('step3.author') }}</h2>
            <p class="note">{{ $t('groups.stance') }}</p>
            <button type="button" :aria-pressed="author === ''" @click="author = ''"><span>{{ $t('step3.everyone') }}</span><em>{{ statements.length }}</em></button>
            <button v-for="item in authors" :key="item.name" type="button" :aria-pressed="author === item.name" @click="author = item.name">
              <FishMark :stance="stances[item.name]" /><span>{{ item.name }}<template v-if="stances[item.name]">, {{ $t(`step2.stance_${stances[item.name]}`) }}</template></span><em>{{ item.count }}</em>
            </button>
          </div>
          <label v-if="phase === 'finished' && lastRound > 1" class="group">
            <span>{{ $t('step3.jump') }}</span>
            <select :value="''" @change="jumpTo($event.target)">
              <option value="" disabled>–</option>
              <option v-for="round in roundNumbers" :key="round" :value="round">{{ round || $t('step3.beginning') }}</option>
            </select>
          </label>

          <div class="quiet">
            <button v-if="phase === 'running'" type="button" class="link" :disabled="stopping" @click="stop">{{ $t(stopping ? 'step3.stopping' : 'step3.stop') }}</button>
            <button v-if="phase === 'finished' && canContinue" type="button" class="link" :disabled="resuming" @click="resume">{{ $t(continueText) }}</button>
            <button v-if="phase === 'finished' && reportId && !reportInProgress" type="button" class="link" :disabled="creatingReport" @click="createReport">
              {{ $t(creatingReport ? 'step3.creatingReport' : 'step3.newReport') }}
            </button>
          </div>
          <p v-if="notice" class="note" role="status">{{ notice }}</p>
        </div>
      </section>

      <section class="results" :aria-label="$t('step3.statements')">
        <p v-if="gone" class="problem gone" role="alert">{{ $t('sources.gone') }}</p>
        <section v-for="group in groups" :id="`round-${group.round}`" :key="group.round" class="round">
          <h2>{{ group.round ? $t('step3.roundTitle', { round: group.round }) : $t('step2.openingPostsShort') }}</h2>
          <article v-for="item in group.statements" :id="item.number" :key="item.number" class="say" :class="{ found: item.number === marked }">
            <FishMark :stance="stances[item.author]" />
            <div>
              <h3>
                {{ item.author }}
                <a v-if="item.parentNumber" class="link" :href="`#${item.parentNumber}`" @click.prevent="show(item.parentNumber)">{{ $t(`step3.to_${item.kind}`, { name: item.parent }) }}</a>
                <span v-else>{{ item.parent ? $t(`step3.to_${item.kind}`, { name: item.parent }) : $t(`step3.kind_${item.kind}`) }}</span>
                <span>{{ item.number }}</span>
              </h3>
              <!-- 找不到原帖时没有链接，直接显示被引用的内容 -->
              <blockquote v-if="item.parentText && !item.parentNumber" class="note">{{ item.parentText }}</blockquote>
              <p>{{ item.text }}</p>
            </div>
          </article>
        </section>
        <p v-if="chosen.length > visibleCount" class="more">
          <button type="button" class="link" @click="visibleCount += PAGE">{{ $t('step3.showMore', { n: chosen.length - visibleCount }) }}</button>
        </p>
      </section>
    </main>
  </WorkflowPage>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { checkReport, generateReport } from '../api/report'
import { getRunStatus, getRunStatusDetail, getSimulationConfig, startSimulation, stopSimulation } from '../api/simulation'
import FishMark from '../components/FishMark.vue'
import ProblemNote from '../components/ProblemNote.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { addLog } from '../store/log'
import { loadRun } from '../store/run'
import { numberStatements } from '../utils/statements'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const props = defineProps({ simulationId: { type: String, required: true } })

// 只有刚从人物页面开始讨论时才有该参数
const maxRounds = Number(route.query.maxRounds) || undefined

const PAGE = 30
const MANY_AUTHORS = 12
const POLL_INTERVAL_MS = 3000
const FINISHED = ['completed', 'stopped']
// 偶尔的调用失败不影响结果；超过这个比例时讨论已不完整
const FAILED_TURNS_LIMIT = 0.1

const phase = ref(maxRounds ? 'starting' : 'loading') // loading | starting | running | saving | finished | failed | idle
const status = ref({})
const actions = ref([])
const stances = ref({}) // 名称 -> 态度
const error = ref('')
const notice = ref('')
const stopping = ref(false)
const resuming = ref(false)
const creatingReport = ref(false)
const reportId = ref(null)
const reportInProgress = ref(false)
const author = ref('')
const visibleCount = ref(PAGE)
const gone = ref(false) // 报告引用的发言不在这次讨论中
const marked = ref('') // 从报告或链接打开的发言

let timer = null
let active = true

const currentRound = computed(() =>
  Math.max(status.value.twitter_current_round || 0, status.value.reddit_current_round || 0))
const percent = computed(() => status.value.total_rounds ? (currentRound.value / status.value.total_rounds) * 100 : 0)

// 中断、被停止或达到上限的讨论可以从最后一个完成的轮次继续
const canContinue = computed(() => ['finished', 'failed'].includes(phase.value) && status.value.can_resume &&
  (status.value.runner_status !== 'completed' || status.value.token_limit_reached))
const continueText = computed(() => status.value.token_limit_reached ? 'step3.continueWithoutLimit' : 'step3.continue')

const manyFailedTurns = computed(() => status.value.failed_turns > status.value.turns * FAILED_TURNS_LIMIT)

const statements = computed(() => numberStatements(actions.value))

const authors = computed(() => {
  const counts = new Map()
  statements.value.forEach(item => counts.set(item.author, (counts.get(item.author) || 0) + 1))
  return [...counts].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count)
})

// 讨论进行时最新的在前，结束后按顺序阅读
const chosen = computed(() => {
  const found = author.value ? statements.value.filter(item => item.author === author.value) : statements.value
  return phase.value === 'finished' ? found : [...found].reverse()
})

const groups = computed(() => {
  const byRound = new Map()
  for (const item of chosen.value.slice(0, visibleCount.value)) {
    if (!byRound.has(item.round)) byRound.set(item.round, [])
    byRound.get(item.round).push(item)
  }
  const order = phase.value === 'finished' ? 1 : -1
  return [...byRound].map(([round, items]) => ({ round, statements: items })).sort((a, b) => order * (a.round - b.round))
})
const roundNumbers = computed(() => [...new Set(chosen.value.map(item => item.round))].sort((a, b) => a - b))
const lastRound = computed(() => roundNumbers.value.at(-1) || 0)

const summary = computed(() => {
  const count = (...types) => actions.value.filter(action => types.includes(action.action_type)).length
  const n = statements.value.length
  return [
    t('step3.summary', {
      statements: t('step3.countStatements', { n }, n),
      people: t('step3.countAuthors', { n: authors.value.length }, authors.value.length),
      rounds: t('run.rounds', { n: currentRound.value }, currentRound.value)
    }),
    t('step3.reactions', {
      likes: count('LIKE_POST', 'LIKE_COMMENT'), dislikes: count('DISLIKE_POST', 'DISLIKE_COMMENT'), reposts: count('REPOST')
    })
  ].join(' ')
})

watch(author, () => { visibleCount.value = PAGE })

/** 显示一条发言，需要时加载到它所在的位置 */
const show = async (number) => {
  if (!statements.value.some(item => item.number === number)) return
  author.value = ''
  await nextTick()
  visibleCount.value = Math.max(visibleCount.value, chosen.value.findIndex(item => item.number === number) + 1)
  marked.value = number
  await nextTick()
  document.getElementById(number)?.scrollIntoView({ block: 'center' })
}

// 报告保留自己的编号：重新开始讨论后，同一编号可能是另一句话，因此核对作者和内容
let linkOpened = false
const openLinked = () => {
  if (linkOpened || !route.hash || !statements.value.length) return
  linkOpened = true
  const { author: name, text } = window.history.state || {}
  const linked = text ? statements.value.find(item => item.author === name && item.text === text) : null
  if (text && !linked) gone.value = true
  else show(linked ? linked.number : route.hash.slice(1))
}

const jumpTo = async (select) => {
  const round = Number(select.value)
  select.value = ''
  const last = chosen.value.findLastIndex(item => item.round <= round)
  visibleCount.value = Math.max(visibleCount.value, last + 1)
  await nextTick()
  document.getElementById(`round-${round}`)?.scrollIntoView()
}

watch(phase, async (value) => {
  if (value !== 'finished') return
  loadRun(props.simulationId)
  try {
    const { data } = await checkReport(props.simulationId)
    reportInProgress.value = data.has_report && !['completed', 'failed'].includes(data.report_status)
    if (data.report_status !== 'failed') reportId.value = data.report_id
  } catch (err) {
    addLog(err.message)
  }
}, { immediate: true })

const applyStatus = (data) => {
  if (data.current_round !== status.value.current_round) {
    addLog(t('step3.round', { current: data.current_round || 0, total: data.total_rounds || '–' }))
  }
  status.value = data
  const state = data.runner_status
  if (state === 'failed') {
    phase.value = 'failed'
    error.value = data.error || t('common.unknownError')
  } else if (FINISHED.includes(state)) {
    phase.value = 'finished'
    notice.value = ''
  } else if (state === 'idle') {
    phase.value = 'idle'
  } else {
    const allRoundsDone = data.twitter_completed && data.reddit_completed
    phase.value = state === 'stopping' || allRoundsDone ? 'saving' : 'running'
  }
}

const poll = async () => {
  try {
    const [{ data }, detail] = await Promise.all([
      getRunStatus(props.simulationId),
      getRunStatusDetail(props.simulationId)
    ])
    actions.value = detail.data.all_actions || []
    applyStatus(data)
    openLinked()
  } catch (err) {
    // 单次请求失败不代表模拟失败
    console.warn('Run status request failed:', err)
  }
  if (active && ['loading', 'starting', 'running', 'saving'].includes(phase.value)) {
    timer = setTimeout(poll, POLL_INTERVAL_MS)
  }
}

const loadStances = async () => {
  try {
    const { data } = await getSimulationConfig(props.simulationId)
    stances.value = Object.fromEntries(data.agent_configs.map(agent => [agent.entity_name, agent.stance]))
  } catch (err) {
    addLog(err.message)
  }
}

const start = async () => {
  addLog(t('log.startingDualSim'))
  try {
    await startSimulation({
      simulation_id: props.simulationId,
      platform: 'parallel',
      force: true,
      enable_graph_memory_update: true,
      max_rounds: maxRounds
    })
    addLog(t('log.engineStarted'))
    if (!active) return // 用户已打开其他页面
    // 去掉参数：刷新页面时继续显示这次讨论，而不是重新开始
    await router.replace({ name: 'SimulationRun', params: { simulationId: props.simulationId } })
    loadRun(props.simulationId)
    await poll()
  } catch (err) {
    phase.value = 'failed'
    error.value = err.message
    addLog(t('log.startException', { error: err.message }))
  }
}

const resume = async () => {
  resuming.value = true
  notice.value = ''
  try {
    await startSimulation({
      simulation_id: props.simulationId,
      platform: 'parallel',
      resume: true,
      ignore_limit: Boolean(status.value.token_limit_reached),
      enable_graph_memory_update: true
    })
    error.value = ''
    phase.value = 'running'
    await poll()
  } catch (err) {
    notice.value = err.message
  } finally {
    resuming.value = false
  }
}

const stop = async () => {
  stopping.value = true
  addLog(t('log.stoppingSim'))
  try {
    await stopSimulation({ simulation_id: props.simulationId })
  } catch (err) {
    // 写入图谱需要时间，后端可能先返回“仍在停止”
    notice.value = err.message
  } finally {
    stopping.value = false
  }
}

const createReport = async () => {
  creatingReport.value = true
  error.value = ''
  try {
    const { data } = await generateReport({ simulation_id: props.simulationId, force_regenerate: true })
    router.push({ name: 'Report', params: { reportId: data.report_id } })
  } catch (err) {
    error.value = err.message
    addLog(t('log.reportGenException', { error: err.message }))
    creatingReport.value = false
  }
}

onMounted(() => {
  loadStances()
  if (maxRounds) {
    start()
  } else {
    loadRun(props.simulationId)
    poll()
  }
})

onUnmounted(() => {
  active = false
  clearTimeout(timer)
})
</script>

<style scoped>
.who {
  margin-top: var(--s5);
}

.who > .note {
  margin-bottom: var(--s2);
}

.who h2 {
  font-size: 19px;
}

.who button {
  display: flex;
  gap: 14px;
  align-items: center;
  width: 100%;
  min-height: 36px;
  padding: 3px 0;
  border: 0;
  background: none;
  text-align: left;
}

.who button:hover span {
  text-decoration: underline;
}

.who [aria-pressed='true'] {
  font-weight: 700;
}

.who em {
  margin-left: auto;
  color: var(--slate);
  font-style: normal;
  font-variant-numeric: lining-nums tabular-nums;
}

.gone {
  margin: 0 0 var(--s5);
}

.quiet + .note {
  margin-top: var(--s3);
}

.round + .round,
.more {
  margin-top: var(--s6);
}

.round {
  scroll-margin-top: 24px;
}

.round h2 {
  padding-bottom: 10px;
  border-bottom: 2px solid var(--ink);
  font-size: 27px;
}

blockquote {
  display: -webkit-box;
  max-width: 42em;
  margin: 6px 0;
  padding-left: 14px;
  overflow: hidden;
  border-left: 3px solid var(--line);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
}

.found p {
  text-decoration: underline;
  text-decoration-color: #A9C3D6;
  text-decoration-thickness: 2px;
  text-underline-offset: 4px;
}
</style>
