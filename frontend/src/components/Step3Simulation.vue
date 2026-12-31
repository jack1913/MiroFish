<template>
  <div class="wf">
    <div class="wf-body">
      <h1 v-if="phase !== 'loading'">{{ $t(`step3.title_${phase}`) }}</h1>

      <div v-if="error" class="wf-problem" role="alert">
        <strong>{{ $t('step3.failed') }}</strong>
        {{ error }}
      </div>
      <p v-else-if="phase !== 'loading'" class="wf-muted">{{ $t(`step3.text_${phase}`) }}</p>

      <p v-if="manyFailedTurns" class="wf-problem" role="alert">
        <strong>{{ $t('step3.failedTurnsTitle') }}</strong>
        {{ $t('step3.failedTurnsText', { failed: status.failed_turns, total: status.turns, error: status.last_turn_error }) }}
      </p>

      <p v-if="phase === 'finished' && status.token_limit_reached" class="wf-problem">
        <strong>{{ $t('step3.limitTitle') }}</strong>
        {{ $t('step3.limitText', { current: currentRound, total: status.total_rounds }) }}
      </p>

      <template v-if="phase === 'running' || phase === 'saving'">
        <progress class="wf-progress" max="100" :value="phase === 'saving' ? undefined : percent"></progress>
        <p v-if="phase === 'running'" class="wf-muted" role="status">
          {{ $t('step3.round', { current: currentRound, total: status.total_rounds || '–' }) }}
        </p>
      </template>

      <div class="wf-actions">
        <router-link v-if="phase === 'finished' && reportId" class="wf-button" :to="{ name: 'Report', params: { reportId } }">
          {{ $t('step3.openReport') }}
        </router-link>
        <button v-if="phase === 'finished' && !reportInProgress" type="button" :class="reportId ? 'wf-link' : 'wf-button'" :disabled="creatingReport" @click="createReport">
          {{ creatingReport ? $t('step3.creatingReport') : $t(reportId ? 'step3.newReport' : 'step3.createReport') }}
        </button>
        <button v-if="canContinue" type="button" :class="phase === 'failed' ? 'wf-button' : 'wf-link'" :disabled="resuming" @click="resume">
          {{ $t(status.token_limit_reached ? 'step3.continueWithoutLimit' : 'step3.continue') }}
        </button>
        <button v-if="phase === 'running'" type="button" class="wf-link" :disabled="stopping" @click="stop">
          {{ stopping ? $t('step3.stopping') : $t('step3.stop') }}
        </button>
        <router-link v-if="['finished', 'failed', 'idle'].includes(phase)" :to="{ name: 'Simulation', params: { simulationId } }">
          {{ $t('step3.back') }}
        </router-link>
      </div>
      <p v-if="notice" class="wf-muted" role="status">{{ notice }}</p>

      <section v-if="statements.length > 0">
        <h2>{{ $t('step3.statements', { count: statements.length }) }}</h2>
        <p class="wf-muted">{{ $t('step3.reactions', reactions) }}</p>

        <label class="author">
          {{ $t('step3.author') }}
          <select v-model="author">
            <option value="">{{ $t('step3.everyone') }}</option>
            <option v-for="item in authors" :key="item.name" :value="item.name">{{ item.name }} ({{ item.count }})</option>
          </select>
        </label>

        <ul class="feed">
          <li v-for="item in visibleStatements" :key="item.key">
            <p class="meta">
              <strong>{{ item.agent_name }}</strong>
              <span class="wf-muted">{{ $t(`step3.kind_${item.action_type}`) }}, {{ $t('step3.roundShort', { round: item.round_num }) }}</span>
            </p>
            <blockquote v-if="item.action_args.original_content">
              {{ item.action_args.original_author_name }}: {{ item.action_args.original_content }}
            </blockquote>
            <p class="text">{{ item.action_args.quote_content || item.action_args.content }}</p>
          </li>
        </ul>
        <button v-if="filteredStatements.length > visibleCount" type="button" class="wf-link" @click="visibleCount += PAGE">
          {{ $t('step3.showMore') }}
        </button>
      </section>

      <TokenUsage v-if="simulationId" :simulationId="simulationId" />
      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { startSimulation, stopSimulation, getRunStatus, getRunStatusDetail } from '../api/simulation'
import { checkReport, generateReport } from '../api/report'
import TechnicalLog from './TechnicalLog.vue'
import TokenUsage from './TokenUsage.vue'

const router = useRouter()
const { t } = useI18n()

const props = defineProps({
  simulationId: String,
  // 仅当用户刚刚点击“开始讨论”时才有值
  maxRounds: Number,
  systemLogs: Array
})

const emit = defineEmits(['add-log', 'update-status'])

const PAGE = 30
const POLL_INTERVAL_MS = 3000
const STATEMENTS = ['CREATE_POST', 'QUOTE_POST', 'CREATE_COMMENT']
const FINISHED = ['completed', 'stopped']
// 偶尔的调用失败不影响结果；超过这个比例时讨论已不完整
const FAILED_TURNS_LIMIT = 0.1

const addLog = (message) => emit('add-log', message)

const phase = ref(props.maxRounds ? 'starting' : 'loading') // loading | starting | running | saving | finished | failed | idle
const status = ref({})
const actions = ref([])
const error = ref('')
const notice = ref('')
const stopping = ref(false)
const resuming = ref(false)
const creatingReport = ref(false)
const reportId = ref(null)
const reportInProgress = ref(false)
const author = ref('')
const visibleCount = ref(PAGE)

let timer = null
let active = true

const currentRound = computed(() =>
  Math.max(status.value.twitter_current_round || 0, status.value.reddit_current_round || 0))
const percent = computed(() => status.value.total_rounds ? (currentRound.value / status.value.total_rounds) * 100 : 0)

// 中断、被停止或达到上限的讨论可以从最后一个完成的轮次继续
const canContinue = computed(() => ['finished', 'failed'].includes(phase.value) && status.value.can_resume &&
  (status.value.runner_status !== 'completed' || status.value.token_limit_reached))

const manyFailedTurns = computed(() => status.value.failed_turns > status.value.turns * FAILED_TURNS_LIMIT)

const statements = computed(() => actions.value
  .filter(action => STATEMENTS.includes(action.action_type))
  .map(action => ({
    ...action,
    key: `${action.platform}-${action.agent_id}-${action.timestamp}`
  }))
  .sort((a, b) => b.timestamp.localeCompare(a.timestamp)))

const authors = computed(() => {
  const counts = new Map()
  statements.value.forEach(item => counts.set(item.agent_name, (counts.get(item.agent_name) || 0) + 1))
  return [...counts].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count)
})

const filteredStatements = computed(() => author.value
  ? statements.value.filter(item => item.agent_name === author.value)
  : statements.value)
const visibleStatements = computed(() => filteredStatements.value.slice(0, visibleCount.value))

const reactions = computed(() => {
  const count = (...types) => actions.value.filter(action => types.includes(action.action_type)).length
  return {
    likes: count('LIKE_POST', 'LIKE_COMMENT'),
    dislikes: count('DISLIKE_POST', 'DISLIKE_COMMENT'),
    reposts: count('REPOST')
  }
})

watch(author, () => { visibleCount.value = PAGE })

watch(phase, async (value) => {
  if (value === 'loading') return
  emit('update-status', { finished: 'completed', failed: 'error', idle: 'completed' }[value] || 'processing')
  if (value === 'finished') {
    try {
      const { data } = await checkReport(props.simulationId)
      reportInProgress.value = data.has_report && !['completed', 'failed'].includes(data.report_status)
      if (data.report_status !== 'failed') reportId.value = data.report_id
    } catch (err) {
      addLog(err.message)
    }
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
  } catch (err) {
    // 单次请求失败不代表模拟失败
    console.warn('Run status request failed:', err)
  }
  if (active && ['loading', 'starting', 'running', 'saving'].includes(phase.value)) {
    timer = setTimeout(poll, POLL_INTERVAL_MS)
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
      max_rounds: props.maxRounds
    })
    addLog(t('log.engineStarted'))
    // 去掉参数：刷新页面时继续显示这次讨论，而不是重新开始
    await router.replace({ name: 'SimulationRun', params: { simulationId: props.simulationId } })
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

onMounted(() => props.maxRounds ? start() : poll())

onUnmounted(() => {
  active = false
  clearTimeout(timer)
})
</script>

<style scoped>
.author {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 18px 0 6px;
}

select {
  max-width: 100%;
  padding: 8px 12px;
  border: 2px solid #8C8C8C;
  border-radius: 0;
  background: #FFF;
  color: inherit;
  font: inherit;
}

select:focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

.feed {
  margin-bottom: 14px;
  list-style: none;
}

.feed li {
  padding: 18px 0;
  border-bottom: 1px solid var(--line);
  overflow-wrap: anywhere;
}

.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 12px;
  margin-bottom: 4px;
}

.text {
  white-space: pre-line;
}

blockquote {
  display: -webkit-box;
  max-width: 42em;
  margin: 8px 0;
  padding-left: 14px;
  overflow: hidden;
  border-left: 2px solid var(--line);
  color: var(--muted);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}
</style>
