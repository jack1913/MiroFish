<template>
  <WorkflowPage :step="2">
    <!-- 正在创建 -->
    <main v-if="!ready" class="page flow">
      <section class="you">
        <h1>{{ $t('step2.titleCreating') }}</h1>
        <ProblemNote v-if="error" :title="$t('step2.failed')">{{ error }}</ProblemNote>
        <div v-if="error" class="action"><button type="button" class="go" @click="prepare">{{ $t('step2.retry') }}</button></div>
        <template v-else>
          <p class="sentence">{{ $t('step2.waitText') }}</p>
          <progress max="100" :value="progress"></progress>
          <p class="note" role="status">{{ progressText }}</p>
        </template>
      </section>
      <section v-if="people.length" class="results">
        <h2>{{ $t('step2.peopleTitle') }}</h2>
        <PeopleList :people="people" @open="openPerson" />
      </section>
    </main>

    <!-- 已经讨论过 -->
    <main v-else-if="alreadyRun" class="page flow">
      <section class="you">
        <h1>{{ $t('step2.titlePast') }}</h1>
        <RunSentence :count="participants.length" :plan="plan" :names="nameOf" past />
        <div class="action">
          <router-link v-if="run.reportId" class="go" :to="{ name: 'Report', params: { reportId: run.reportId } }">{{ $t('step3.openReport') }}</router-link>
          <router-link v-else class="go" :to="{ name: 'SimulationRun', params: { simulationId } }">{{ $t('step4.discussion') }}</router-link>
        </div>
        <div class="quiet">
          <router-link v-if="run.reportId" :to="{ name: 'SimulationRun', params: { simulationId } }">{{ $t('step4.discussion') }}</router-link>
          <router-link :to="{ query: view === 'start' ? {} : { view: 'start' } }">{{ $t(view === 'start' ? 'run.showPeople' : 'run.beginningPast') }}</router-link>
          <button type="button" class="link" @click="restartDialog.showModal()">{{ $t('step2.startAgain') }}</button>
        </div>
      </section>
      <section class="results">
        <DiscussionStart v-if="view === 'start'" :posts="openingPosts" :direction="simulationConfig.event_config?.narrative_direction" />
        <PeopleList v-else :people="people" @open="openPerson" />
      </section>
    </main>

    <!-- 准备开始 -->
    <main v-else class="page has-bar" :class="{ flow: view !== 'settings' }">
      <section class="you">
        <div class="stay">
          <h1>{{ $t(view === 'settings' ? 'run.settingsTitle' : 'step2.titleReady') }}</h1>
          <RunSentence :count="participants.length" :plan="plan" :length="length" :names="nameOf" />
          <div class="action">
            <button type="button" class="go" :disabled="starting" @click="startDiscussion">{{ $t('step2.start') }}</button>
            <p v-if="estimate" class="note">
              {{ $t(view === 'settings' ? 'plan.estimateParts' : 'plan.estimate', {
                total: compact(estimate.discussion + estimate.graph + estimate.report),
                discussion: compact(estimate.discussion + estimate.graph),
                report: compact(estimate.report)
              }) }}
              {{ $t(estimate.earlier_runs ? 'plan.estimateMeasured' : 'plan.estimateDefault') }}
            </p>
          </div>
          <ProblemNote v-if="planError" ref="planProblem" plain :title="$t('plan.checkSettings')">{{ planError }}</ProblemNote>
          <div class="quiet">
            <router-link v-if="view !== 'settings'" :to="{ query: { view: 'settings' } }">{{ $t('run.settings') }}</router-link>
            <router-link v-if="view" :to="{ query: {} }">{{ $t('run.showPeople') }}</router-link>
            <router-link v-if="view !== 'start'" :to="{ query: { view: 'start' } }">{{ $t('run.beginning') }}</router-link>
            <router-link :to="{ name: 'Compare', params: { simulationId } }">{{ $t('run.compareFirst') }}</router-link>
          </div>
        </div>
      </section>

      <section class="results">
        <DiscussionOptions v-if="view === 'settings'" v-model="plan" v-model:rounds="run.rounds" :people="participants" :lengths="lengths" />
        <DiscussionStart v-else-if="view === 'start'" :posts="openingPosts" :direction="simulationConfig.event_config?.narrative_direction" />
        <template v-else>
          <PeopleList :people="people" editable @open="openPerson" @toggle="toggleExcluded">
            <div v-if="castProblems.length" class="problem">
              <p v-for="problem in castProblems" :key="problem.text">
                <strong>{{ problem.text }}</strong>
                {{ ' ' }}<button type="button" class="link" @click="toggleExcluded(problem.id)">{{ $t('plan.castLeaveOut', { name: problem.name }) }}</button>
              </p>
              <p>{{ $t('plan.castText') }}</p>
            </div>
          </PeopleList>
          <p v-if="simulationConfig.unused_evidence" class="note unused">{{ $t('plan.unusedEvidence', { count: simulationConfig.unused_evidence }) }}</p>
        </template>
      </section>

      <div class="bar"><button type="button" class="go" :disabled="starting" @click="startDiscussion">{{ $t('step2.start') }}</button></div>
    </main>

    <PersonDialog ref="personDialog" :simulationId="simulationId" :person="people[openId]" :editable="ready && !alreadyRun"
      @toggle="toggleExcluded" @changed="personChanged" />

    <BaseDialog v-if="alreadyRun" ref="restartDialog" :label="$t('step2.startAgain')">
      <h2>{{ $t('step2.restartTitle') }}</h2>
      <p>{{ $t('step2.restartConfirm') }}</p>
      <div class="lengths">
        <label v-for="option in lengths" :key="option.key" class="pick">
          <input v-model="run.rounds" type="radio" name="restart-rounds" :value="option.rounds" />
          <span><b>{{ $t(`step2.${option.key}`) }}</b>{{ $t('run.rounds', { n: option.rounds }, option.rounds) }}</span>
        </label>
      </div>
      <p><router-link :to="{ name: 'Compare', params: { simulationId }, query: { view: 'discussions' } }">{{ $t('step2.newVersionInstead') }}</router-link></p>
      <ProblemNote v-if="planError" plain :title="$t('plan.checkSettings')">{{ planError }}</ProblemNote>
      <div class="action">
        <button type="button" class="go" :disabled="starting" @click="startDiscussion">{{ $t('step2.restartNow') }}</button>
        <button type="button" class="link" @click="restartDialog.close()">{{ $t('plan.cancelEdit') }}</button>
      </div>
    </BaseDialog>
  </WorkflowPage>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import {
  checkCast,
  estimateTokens,
  getPrepareStatus,
  getSimulation,
  getSimulationConfigRealtime,
  getSimulationProfilesRealtime,
  prepareSimulation,
  savePlan
} from '../api/simulation'
import BaseDialog from '../components/BaseDialog.vue'
import DiscussionOptions from '../components/DiscussionOptions.vue'
import DiscussionStart from '../components/DiscussionStart.vue'
import PeopleList from '../components/PeopleList.vue'
import PersonDialog from '../components/PersonDialog.vue'
import ProblemNote from '../components/ProblemNote.vue'
import RunSentence from '../components/RunSentence.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { addLog } from '../store/log'
import { loadRun, run } from '../store/run'
import { useNumbers } from '../utils/numbers'

const props = defineProps({ simulationId: { type: String, required: true } })

const { t } = useI18n()
const { compact } = useNumbers()
const route = useRoute()
const router = useRouter()

const POLL_INTERVAL_MS = 2500

const view = computed(() => ['start', 'settings'].includes(route.query.view) ? route.query.view : '')

const profiles = ref([])
const expectedTotal = ref(null)
const simulationConfig = ref(null)
// 该模拟已经运行过：重新开始会清除之前的结果
const alreadyRun = ref(false)
const progress = ref(0)
const progressMessage = ref('')
const error = ref('')
const excluded = ref([])
const plan = ref({ question: '', options: '', events: [], addToGraph: false, tokenLimit: null })
const cast = ref({ same_name: [], similar: [], generic: [] })
const estimate = ref(null)
const planError = ref('')
const planProblem = ref(null)
const starting = ref(false)
const openId = ref(null)
const personDialog = ref(null)
const restartDialog = ref(null)

let taskId = null
let pollTimer = null
let active = true

const ready = computed(() => simulationConfig.value !== null)
const nameOf = (id) => profiles.value[id]?.name

const progressText = computed(() => expectedTotal.value && profiles.value.length < expectedTotal.value
  ? t('step2.progressPeople', { current: profiles.value.length, total: expectedTotal.value })
  : progressMessage.value)

const people = computed(() => {
  const configs = new Map((simulationConfig.value?.agent_configs || []).map(agent => [agent.agent_id, agent]))
  return profiles.value.map((profile, id) => ({
    ...profile,
    id,
    stance: configs.get(id)?.stance,
    excluded: excluded.value.includes(id),
    knows: (simulationConfig.value?.relationships || [])
      .filter(pair => pair.accounts.includes(id))
      .map(pair => nameOf(pair.accounts.find(other => other !== id)))
  }))
})
const participants = computed(() => people.value.filter(person => !person.excluded))

const firstPosts = computed(() => simulationConfig.value?.event_config?.initial_posts || [])
const openingPosts = computed(() => firstPosts.value.map(post => ({ content: post.content, person: people.value[post.poster_agent_id] })))

const castProblems = computed(() => {
  // 保留发表开场帖子的账号，否则可能没有可以讨论的内容
  const authors = firstPosts.value.map(post => post.poster_agent_id)
  const pair = (key) => ([first, second]) => {
    const id = authors.includes(first) ? second : first
    return { id, name: nameOf(id), text: t(key, { first: nameOf(first), second: nameOf(second) }) }
  }
  return [
    ...cast.value.same_name.map(pair('plan.castSameName')),
    ...cast.value.similar.map(pair('plan.castSimilar')),
    ...cast.value.generic.map(id => ({ id, name: nameOf(id), text: t('plan.castGeneric', { name: nameOf(id) }) }))
  ]
})

const lengths = computed(() => {
  const time = simulationConfig.value?.time_config
  const planned = Math.floor((time?.total_simulation_hours * 60) / time?.minutes_per_round) || 0
  // 实测：62 个账号、40 轮约 28 分钟，其中包括写入图谱
  const minutes = (rounds) => Math.max(1, Math.round(rounds * participants.value.length * 0.011))
  return [
    { key: 'lengthQuick', rounds: 10 },
    { key: 'lengthStandard', rounds: 40 },
    { key: 'lengthFull', rounds: planned }
  ].filter((option, index) => index < 2 || option.rounds > 40)
    .map(option => ({ ...option, minutes: minutes(option.rounds) }))
})
const length = computed(() => lengths.value.find(option => option.rounds === run.rounds))

const openPerson = (id) => {
  openId.value = id
  personDialog.value.showModal()
}

const personChanged = ({ id, persona, stance }) => {
  profiles.value[id].persona = persona
  simulationConfig.value.agent_configs.find(agent => agent.agent_id === id).stance = stance
  loadHint(cast, checkCast(props.simulationId, excluded.value))
}

const toggleExcluded = (id) => {
  excluded.value = excluded.value.includes(id)
    ? excluded.value.filter(item => item !== id)
    : [...excluded.value, id]
}

// 只是提示：失败时不影响开始讨论
const loadHint = async (target, request) => {
  try {
    target.value = (await request).data
  } catch (err) {
    addLog(err.message)
  }
}

const canPlan = computed(() => ready.value && !alreadyRun.value)

watch([canPlan, excluded], () => {
  if (canPlan.value) loadHint(cast, checkCast(props.simulationId, excluded.value))
})

watch([canPlan, excluded, () => run.rounds, () => plan.value.addToGraph, () => plan.value.question.trim() !== ''], () => {
  if (!canPlan.value) return
  loadHint(estimate, estimateTokens(props.simulationId, {
    rounds: run.rounds,
    excluded: excluded.value.join(','),
    poll: plan.value.question.trim() !== '',
    add_to_graph: plan.value.addToGraph
  }))
})

// 设置页面打开后滚动到所选的部分
watch([() => route.hash, ready], async () => {
  if (!route.hash || !ready.value) return
  await nextTick()
  document.getElementById(route.hash.slice(1))?.scrollIntoView()
}, { immediate: true })

const fail = (message) => {
  clearTimeout(pollTimer)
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
    await Promise.all([loadProfiles(), loadRun(props.simulationId)])
    readPlan(data.config)
    simulationConfig.value = data.config
    addLog(t('log.envSetupComplete'))
  } else if (data.is_generating) {
    pollLater(loadConfigSafely)
  } else {
    fail(t('log.configNotGenerating'))
  }
}

const loadConfigSafely = () => loadConfig().catch(err => fail(t('log.loadConfigFailed', { error: err.message })))

const pollLater = (work) => {
  if (active) pollTimer = setTimeout(work, POLL_INTERVAL_MS)
}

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
  pollLater(poll)
}

const prepare = async () => {
  error.value = ''
  addLog(t('log.preparingSimEnv'))
  try {
    const simulation = (await getSimulation(props.simulationId)).data
    // 失败的讨论也有可以继续的内容；人物准备失败时 config_generated 为 false
    alreadyRun.value = ['running', 'stopping', 'paused', 'completed', 'stopped'].includes(simulation.status) ||
      (simulation.status === 'failed' && simulation.config_generated)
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
    pollLater(poll)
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

const save = () => {
  const { question, options, events, addToGraph, tokenLimit } = plan.value
  const lines = options.split('\n').map(line => line.trim()).filter(Boolean)
  return savePlan(props.simulationId, {
    excluded: excluded.value,
    events,
    poll: question.trim() || lines.length > 0 ? { question, options: lines } : null,
    add_to_graph: addToGraph,
    token_limit: tokenLimit || null
  })
}

const showPlanError = async (message, view) => {
  planError.value = message
  if (view && !alreadyRun.value) await router.push({ query: { view } })
  await nextTick()
  planProblem.value?.$el.scrollIntoView({ block: 'nearest' })
}

const startDiscussion = async () => {
  planError.value = ''
  if (plan.value.events.some(event => event.round > run.rounds)) {
    showPlanError(t('plan.eventTooLate', { rounds: run.rounds }), 'settings')
    return
  }
  starting.value = true
  try {
    await save()
    leaving = true
    await router.push({ name: 'SimulationRun', params: { simulationId: props.simulationId }, query: { maxRounds: run.rounds } })
  } catch (err) {
    showPlanError(err.message, participants.value.length < 2 ? '' : 'settings')
  } finally {
    starting.value = false
  }
}

// 比较页面使用已保存的设置；已经结束的讨论保留它当时的设置
let leaving = false
onBeforeRouteLeave(async (to) => {
  if (leaving || !canPlan.value) return true
  planError.value = ''
  try {
    await save()
  } catch (err) {
    addLog(err.message)
    if (to.name === 'Compare') {
      showPlanError(err.message)
      return false
    }
  }
  return true
})

onMounted(() => {
  loadRun(props.simulationId)
  prepare()
})
onUnmounted(() => {
  active = false
  clearTimeout(pollTimer)
})
</script>

<style scoped>
.unused {
  margin-top: var(--s3);
}

.lengths {
  margin-top: var(--s3);
}
</style>
