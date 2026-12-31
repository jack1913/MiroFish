<template>
  <div class="wf">
    <div class="wf-body">
      <h1>{{ ready ? $t('step2.titleReady', { count: profiles.length }) : $t('step2.titleCreating') }}</h1>

      <div v-if="error" class="wf-problem" role="alert">
        <strong>{{ $t('step2.failed') }}</strong>
        {{ error }}
      </div>
      <p v-else class="wf-muted">{{ ready ? $t('step2.checkText') : $t('step2.waitText') }}</p>

      <template v-if="!ready && !error">
        <progress class="wf-progress" max="100" :value="progress"></progress>
        <p class="wf-muted" role="status">{{ progressText }}</p>
      </template>

      <!-- 立场分布 -->
      <section v-if="ready && stances.length > 0">
        <h2>{{ $t('step2.stancesTitle') }}</h2>
        <div class="stance-bar" aria-hidden="true">
          <span v-for="item in stances" :key="item.stance" :class="item.stance" :style="{ flexGrow: item.count }"></span>
        </div>
        <div class="filters">
          <button
            v-for="item in stances"
            :key="item.stance"
            type="button"
            :aria-pressed="stanceFilter === item.stance"
            @click="stanceFilter = stanceFilter === item.stance ? null : item.stance"
          >
            <span class="mark" :class="item.stance"></span>{{ stanceLabel(item.stance) }} {{ item.count }}
          </button>
        </div>
      </section>

      <!-- 人物 -->
      <section v-if="profiles.length > 0">
        <h2 v-if="!ready">{{ $t('step2.peopleTitle') }}</h2>
        <div v-if="castProblems.length" class="wf-problem">
          <strong>{{ $t('plan.castTitle') }}</strong>
          <ul>
            <li v-for="problem in castProblems" :key="problem.text">
              {{ problem.text }}
              <button type="button" class="wf-link" @click="toggleExcluded(problem.id)">
                {{ $t('plan.castLeaveOut', { name: problem.name }) }}
              </button>
            </li>
          </ul>
          {{ $t('plan.castText') }}
        </div>
        <p v-if="simulationConfig?.unused_evidence" class="wf-muted">
          {{ $t('plan.unusedEvidence', { count: simulationConfig.unused_evidence }) }}
        </p>
        <ul class="people">
          <li v-for="person in visiblePeople" :key="person.id">
            <details>
              <summary>
                <span class="mark" :class="person.stance" :title="person.stance && stanceLabel(person.stance)"></span>
                <span class="name" :class="{ excluded: person.excluded }">{{ person.name }}</span>
                <span class="wf-muted role">{{ person.excluded ? $t('plan.excluded') : person.profession }}</span>
              </summary>
              <div class="profile">
                <p>{{ person.bio }}</p>
                <p v-if="person.interested_topics?.length" class="wf-muted">
                  {{ $t('step2.interests', { topics: person.interested_topics.join(', ') }) }}
                </p>
                <p v-if="person.knows.length" class="wf-muted">{{ $t('plan.knows', { names: person.knows.join(', ') }) }}</p>
                <p v-if="person.evidence?.length" class="wf-muted">
                  {{ $t('plan.evidence', { text: person.evidence.join(' / ') }) }}
                </p>
                <form v-if="editing?.id === person.id" @submit.prevent="savePerson">
                  <label class="field">
                    <span>{{ $t('plan.editText') }}</span>
                    <textarea v-model="editing.persona" rows="10" required maxlength="5000"></textarea>
                  </label>
                  <label class="field">
                    <span>{{ $t('plan.editStance') }}</span>
                    <select v-model="editing.stance">
                      <option v-for="stance in STANCES" :key="stance" :value="stance">{{ stanceLabel(stance) }}</option>
                    </select>
                  </label>
                  <p v-if="editError" class="wf-problem" role="alert">{{ editError }}</p>
                  <button type="submit" class="wf-button">{{ $t('plan.savePerson') }}</button>
                  <button type="button" class="wf-link" @click="editing = null">{{ $t('plan.cancelEdit') }}</button>
                </form>
                <template v-else>
                  <p class="wf-muted persona">{{ person.persona }}</p>
                  <div v-if="ready" class="person-actions">
                    <button type="button" class="wf-link" @click="toggleExcluded(person.id)">
                      {{ person.excluded ? $t('plan.include') : $t('plan.exclude') }}
                    </button>
                    <button v-if="!alreadyRun" type="button" class="wf-link" @click="edit(person)">
                      {{ $t('plan.editPerson') }}
                    </button>
                  </div>
                </template>
              </div>
            </details>
          </li>
        </ul>
        <button v-if="people.length > visiblePeople.length" type="button" class="wf-link" @click="showAll = true">
          {{ $t('step2.showAll', { count: people.length }) }}
        </button>
      </section>

      <template v-if="ready">
        <!-- 开场 -->
        <section>
          <h2>{{ $t('step2.openingTitle') }}</h2>
          <p>{{ simulationConfig.event_config?.narrative_direction }}</p>
          <details v-if="openingPosts.length > 0" class="opening">
            <summary>{{ $t('step2.openingPosts', { count: openingPosts.length }) }}</summary>
            <blockquote v-for="(post, index) in openingPosts" :key="index">
              <p>{{ post.content }}</p>
              <cite>{{ profiles[post.poster_agent_id]?.name }}</cite>
            </blockquote>
          </details>
        </section>

        <!-- 轮数 -->
        <fieldset>
          <legend>{{ $t('step2.lengthTitle') }}</legend>
          <label v-for="option in lengthOptions" :key="option.rounds">
            <input v-model="rounds" type="radio" name="rounds" :value="option.rounds" />
            <span>
              <strong>{{ $t(`step2.${option.key}`) }}</strong>
              <span class="wf-muted">{{ $t('step2.lengthDetails', { rounds: option.rounds, minutes: estimateMinutes(option.rounds) }) }}</span>
            </span>
          </label>
        </fieldset>

        <QuickTest :simulationId="simulationId" :people="participants" :posts="openingPosts.map(post => post.content)" />
        <DiscussionOptions v-model="plan" :people="participants" :rounds="rounds" />
        <MessageVersions
          v-if="openingPosts.length > 0"
          :simulationId="simulationId"
          :posts="openingPosts.map(post => ({ content: post.content, author: profiles[post.poster_agent_id]?.name }))"
          :beforeCreate="saveBeforeCopy"
        />

        <p v-if="estimate" class="wf-muted">
          {{ $t('plan.estimate', {
            total: tokens(estimate.discussion + estimate.graph + estimate.report),
            discussion: tokens(estimate.discussion + estimate.graph),
            report: tokens(estimate.report)
          }) }}
          {{ $t(estimate.earlier_runs ? 'plan.estimateMeasured' : 'plan.estimateDefault') }}
        </p>
        <p v-if="planError" class="wf-problem" role="alert">{{ planError }}</p>
        <p v-if="alreadyRun" class="wf-problem">
          <strong>{{ $t('step2.alreadyRunTitle') }}</strong>
          {{ $t('step2.alreadyRunText') }}
        </p>
      </template>

      <div class="wf-actions">
        <button v-if="ready" type="button" class="wf-button" :disabled="starting" @click="startSimulation">
          {{ alreadyRun ? $t('step2.startAgain') : $t('step2.start') }}
        </button>
        <button v-else-if="error" type="button" class="wf-button" @click="prepare">{{ $t('step2.retry') }}</button>
        <button type="button" class="wf-link" @click="$emit('go-back')">{{ $t('step2.back') }}</button>
      </div>

      <TokenUsage v-if="simulationId" :simulationId="simulationId" />
      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  changePerson,
  checkCast,
  estimateTokens,
  prepareSimulation,
  getPrepareStatus,
  getSimulationProfilesRealtime,
  getSimulationConfigRealtime,
  savePlan
} from '../api/simulation'
import DiscussionOptions from './DiscussionOptions.vue'
import MessageVersions from './MessageVersions.vue'
import QuickTest from './QuickTest.vue'
import TechnicalLog from './TechnicalLog.vue'
import TokenUsage from './TokenUsage.vue'

const { t, locale } = useI18n()

const props = defineProps({
  simulationId: String,
  // 该模拟已经运行过：重新开始会清除之前的结果
  alreadyRun: Boolean,
  systemLogs: Array
})

const emit = defineEmits(['go-back', 'next-step', 'add-log'])

const STANCES = ['supportive', 'neutral', 'observer', 'opposing']
const FIRST_VISIBLE = 12
const POLL_INTERVAL_MS = 2500

const profiles = ref([])
const expectedTotal = ref(null)
const simulationConfig = ref(null)
const progress = ref(0)
const progressMessage = ref('')
const error = ref('')
const stanceFilter = ref(null)
const showAll = ref(false)
const rounds = ref(40)
const excluded = ref([])
const plan = ref({ question: '', options: '', events: [], addToGraph: false, tokenLimit: null })
const cast = ref({ same_name: [], similar: [], generic: [] })
const estimate = ref(null)
const planError = ref('')
const starting = ref(false)

let taskId = null
let pollTimer = null
let lastLogged = ''

const ready = computed(() => simulationConfig.value !== null)

const progressText = computed(() => expectedTotal.value && profiles.value.length < expectedTotal.value
  ? t('step2.progressPeople', { current: profiles.value.length, total: expectedTotal.value })
  : progressMessage.value)

const people = computed(() => {
  const configs = new Map((simulationConfig.value?.agent_configs || []).map(agent => [agent.agent_id, agent]))
  return profiles.value.map((profile, index) => ({
    ...profile,
    id: index,
    stance: configs.get(index)?.stance,
    excluded: excluded.value.includes(index),
    knows: (simulationConfig.value?.relationships || [])
      .filter(pair => pair.accounts.includes(index))
      .map(pair => profiles.value[pair.accounts.find(id => id !== index)]?.name)
  })).filter(person => !stanceFilter.value || person.stance === stanceFilter.value)
})

const castProblems = computed(() => {
  const name = (id) => profiles.value[id]?.name
  // 保留发表开场帖子的账号，否则可能没有可以讨论的内容
  const authors = openingPosts.value.map(post => post.poster_agent_id)
  const pair = (key) => ([first, second]) => {
    const id = authors.includes(first) ? second : first
    return { id, name: name(id), text: t(key, { first: name(first), second: name(second) }) }
  }
  return [
    ...cast.value.same_name.map(pair('plan.castSameName')),
    ...cast.value.similar.map(pair('plan.castSimilar')),
    ...cast.value.generic.map(id => ({ id, name: name(id), text: t('plan.castGeneric', { name: name(id) }) }))
  ]
})

const participants = computed(() => profiles.value
  .map((profile, id) => ({ id, name: profile.name, personaLength: profile.persona.length }))
  .filter(person => !excluded.value.includes(person.id)))

const visiblePeople = computed(() => showAll.value ? people.value : people.value.slice(0, FIRST_VISIBLE))

const stances = computed(() => STANCES.map(stance => ({
  stance,
  count: (simulationConfig.value?.agent_configs || []).filter(agent => agent.stance === stance).length
})).filter(item => item.count > 0))

const openingPosts = computed(() => simulationConfig.value?.event_config?.initial_posts || [])

const plannedRounds = computed(() => {
  const time = simulationConfig.value?.time_config
  return Math.floor((time?.total_simulation_hours * 60) / time?.minutes_per_round) || 0
})

const lengthOptions = computed(() => [
  { key: 'lengthQuick', rounds: 10 },
  { key: 'lengthStandard', rounds: 40 },
  { key: 'lengthFull', rounds: plannedRounds.value }
].filter((option, index) => index < 2 || option.rounds > 40))

const stanceLabel = (stance) => t(`step2.stance_${stance}`)

// 实测：62 个账号、40 轮约 28 分钟，其中包括写入图谱
const estimateMinutes = (count) => Math.max(1, Math.round(count * profiles.value.length * 0.011))

const tokens = (count) => count.toLocaleString(locale.value, {
  notation: 'compact', compactDisplay: 'long', maximumSignificantDigits: 2
})

// 只是提示：失败时不影响开始讨论
const loadHint = async (target, request) => {
  try {
    target.value = (await request).data
  } catch (err) {
    addLog(err.message)
  }
}

watch([ready, excluded], () => {
  if (ready.value) loadHint(cast, checkCast(props.simulationId, excluded.value))
})

watch([ready, excluded, rounds, () => plan.value.addToGraph, () => plan.value.question.trim() !== ''], () => {
  if (!ready.value) return
  loadHint(estimate, estimateTokens(props.simulationId, {
    rounds: rounds.value,
    excluded: excluded.value.join(','),
    poll: plan.value.question.trim() !== '',
    add_to_graph: plan.value.addToGraph
  }))
})

const addLog = (message) => {
  if (!message || message === lastLogged) return
  lastLogged = message
  emit('add-log', message)
}

const stopPolling = () => {
  clearTimeout(pollTimer)
  pollTimer = null
}

const fail = (message) => {
  stopPolling()
  error.value = message || t('common.unknownError')
  addLog(t('log.prepareFailedWithError', { error: error.value }))
}

const loadProfiles = async () => {
  const { data } = await getSimulationProfilesRealtime(props.simulationId)
  profiles.value = data.profiles || []
  if (data.total_expected) expectedTotal.value = data.total_expected
}

const loadConfig = async () => {
  const { data } = await getSimulationConfigRealtime(props.simulationId)
  if (data.status === 'failed' || data.error) {
    fail(data.error)
  } else if (data.config_generated && data.config) {
    await loadProfiles()
    readPlan(data.config)
    simulationConfig.value = data.config
    addLog(t('log.envSetupComplete'))
  } else if (data.is_generating) {
    pollTimer = setTimeout(loadConfigSafely, POLL_INTERVAL_MS)
  } else {
    fail(t('log.configNotGenerating'))
  }
}

const loadConfigSafely = () => loadConfig().catch(err => fail(t('log.loadConfigFailed', { error: err.message })))

const poll = async () => {
  try {
    const [{ data }] = await Promise.all([
      getPrepareStatus({ task_id: taskId, simulation_id: props.simulationId }),
      loadProfiles()
    ])
    progress.value = data.progress || 0
    progressMessage.value = data.progress_detail?.current_stage_name || data.message || ''
    addLog(data.message)

    if (data.status === 'failed') {
      fail(data.error)
      return
    }
    if (data.status === 'completed' || data.status === 'ready' || data.already_prepared) {
      await loadConfigSafely()
      return
    }
  } catch (err) {
    // 单次请求失败不中断准备过程
    console.warn('Preparation status request failed:', err)
  }
  if (pollTimer !== null) pollTimer = setTimeout(poll, POLL_INTERVAL_MS)
}

const prepare = async () => {
  error.value = ''
  addLog(t('log.preparingSimEnv'))
  try {
    const { data } = await prepareSimulation({
      simulation_id: props.simulationId,
      use_llm_for_profiles: true,
      parallel_profile_count: 5
    })
    if (data.already_prepared) {
      await loadConfigSafely()
      return
    }
    taskId = data.task_id
    expectedTotal.value = data.expected_entities_count || null
    pollTimer = setTimeout(poll, POLL_INTERVAL_MS)
  } catch (err) {
    fail(err.message)
  }
}

const readPlan = (config) => {
  excluded.value = config.agent_configs.filter(agent => agent.excluded).map(agent => agent.agent_id)
  plan.value = {
    question: config.poll?.question || '',
    options: (config.poll?.options || []).join('\n'),
    events: (config.event_config.scheduled_events || []).map(event => ({ ...event })),
    addToGraph: config.add_to_graph === true,
    tokenLimit: config.token_limit || null
  }
}

const editing = ref(null) // { id, persona, stance }
const editError = ref('')

const edit = ({ id, persona, stance }) => {
  editError.value = ''
  editing.value = { id, persona, stance }
}

const savePerson = async () => {
  const { id, persona, stance } = editing.value
  try {
    await changePerson(props.simulationId, id, { persona, stance })
  } catch (err) {
    editError.value = err.message
    return
  }
  profiles.value[id].persona = persona.trim()
  simulationConfig.value.agent_configs.find(agent => agent.agent_id === id).stance = stance
  editing.value = null
  loadHint(cast, checkCast(props.simulationId, excluded.value))
}

const toggleExcluded = (id) => {
  excluded.value = excluded.value.includes(id)
    ? excluded.value.filter(item => item !== id)
    : [...excluded.value, id]
}

const save = () => {
  const { question, options, events } = plan.value
  const lines = options.split('\n').map(line => line.trim()).filter(Boolean)
  return savePlan(props.simulationId, {
    excluded: excluded.value,
    events,
    poll: question.trim() || lines.length > 0 ? { question, options: lines } : null,
    add_to_graph: plan.value.addToGraph,
    token_limit: plan.value.tokenLimit || null
  })
}

// 已经结束的讨论保留它当时的设置，否则结果会与问题不符
const saveBeforeCopy = async () => {
  if (!props.alreadyRun) await save()
}

const startSimulation = async () => {
  planError.value = ''
  if (plan.value.events.some(event => event.round > rounds.value)) {
    planError.value = t('plan.eventTooLate', { rounds: rounds.value })
    return
  }
  starting.value = true
  try {
    await save()
    emit('next-step', { maxRounds: rounds.value })
  } catch (err) {
    planError.value = err.message
  } finally {
    starting.value = false
  }
}

onMounted(prepare)
onUnmounted(stopPolling)
</script>

<style scoped>
.stance-bar {
  display: flex;
  gap: 2px;
  height: 14px;
  margin: 12px 0;
}

.stance-bar span {
  flex-basis: 0;
}

.supportive { background: #000; }
.neutral { background: #8C8C8C; }
.observer { background: #D0D0D0; }
.opposing { background: var(--accent); }

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.filters button {
  display: flex;
  align-items: center;
  padding: 6px 12px;
  border: 2px solid var(--line);
  background: #FFF;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.filters button:hover,
.filters button[aria-pressed='true'] {
  border-color: var(--ink);
}

.mark {
  display: inline-block;
  width: 12px;
  height: 12px;
  flex-shrink: 0;
  margin-right: 10px;
}

.people {
  margin: 20px 0 12px;
  list-style: none;
}

.people li {
  border-bottom: 1px solid var(--line);
}

.people summary {
  display: grid;
  grid-template-columns: auto minmax(140px, 220px) minmax(0, 1fr);
  align-items: baseline;
  padding: 10px 0;
  cursor: pointer;
}

.people summary:hover .name {
  text-decoration: underline;
}

.name {
  padding-right: 16px;
  font-weight: 600;
}

.excluded {
  color: var(--muted);
  text-decoration: line-through;
}

.person-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 18px;
  margin-top: 10px;
}

.profile form {
  margin-top: 14px;
}

.profile form .wf-link {
  margin-left: 18px;
}

.people details:not([open]) .role {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile {
  padding: 4px 0 18px 22px;
}

.profile p + p {
  margin-top: 10px;
}

.persona {
  white-space: pre-line;
}

.opening summary {
  width: fit-content;
  margin-top: 10px;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}

blockquote {
  margin-top: 14px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

cite {
  color: var(--muted);
  font-style: normal;
}

fieldset {
  margin-top: 36px;
  border: 0;
}

legend {
  margin-bottom: 10px;
  font-size: 1.25rem;
  font-weight: 600;
}

fieldset label {
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 12px 16px;
  border: 2px solid var(--line);
  cursor: pointer;
}

fieldset label + label {
  margin-top: 8px;
}

fieldset label:has(:checked) {
  border-color: var(--ink);
}

fieldset strong {
  display: block;
}

fieldset input {
  accent-color: #000;
}

@media (max-width: 860px) {
  .people summary {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .role {
    grid-column: 2;
  }
}
</style>
