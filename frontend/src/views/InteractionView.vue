<template>
  <WorkflowPage :step="5">
    <main class="page" :class="{ 'results-first': view === 'all' && answers.length }">
      <section id="ask" class="you">
        <div class="stay">
          <h1>{{ $t('step5.title') }}</h1>
          <ProblemNote v-if="loadError" :title="$t('step5.loadFailed')">{{ loadError }}</ProblemNote>
          <div class="modes" role="group" :aria-label="$t('step5.title')">
            <button type="button" :aria-pressed="view === 'one'" @click="choose('one')">{{ $t('step5.one') }}</button>
            <button type="button" :aria-pressed="view === 'all'" @click="choose('all')">{{ $t('step5.all') }}</button>
          </div>

          <div v-if="loaded && !peopleAvailable" class="closed">
            <p><strong>{{ $t('step5.closedTitle') }}</strong> {{ $t('step5.closedText') }}</p>
            <template v-if="canInvite">
              <p>{{ $t('step5.inviteText') }}</p>
              <button type="button" class="go second" :disabled="inviting" @click="invite">{{ $t(inviting ? 'step5.inviting' : 'step5.invite') }}</button>
            </template>
            <p v-if="inviteError" class="against" role="alert">{{ inviteError }}</p>
          </div>

          <!-- 对话 -->
          <template v-if="view === 'one'">
            <label class="field">
              <span>{{ $t('step5.partner') }}</span>
              <select v-model="partner">
                <option :value="AUTHOR">{{ $t('step5.author') }}</option>
                <optgroup v-if="peopleAvailable" :label="$t('step5.people')">
                  <option v-for="person in people" :key="person.id" :value="person.id">{{ partnerRow(person) }}</option>
                </optgroup>
              </select>
            </label>
            <p class="note under">{{ partner === AUTHOR ? $t('step5.authorText') : currentPerson?.bio }}</p>
            <form @submit.prevent="send">
              <label class="field">
                <span>{{ $t('step5.question') }}</span>
                <textarea v-model="question" rows="3" @keydown.enter.exact.prevent="send"></textarea>
              </label>
              <ul v-if="messages.length === 0" class="examples">
                <li v-for="key in exampleKeys" :key="key">
                  <button type="button" class="link" @click="question = $t(`step5.${key}`)">{{ $t(`step5.${key}`) }}</button>
                </li>
              </ul>
              <div class="action"><button type="submit" class="go" :disabled="!question.trim() || sendingTo !== null || !simulationId">{{ $t('step5.send') }}</button></div>
            </form>
          </template>

          <!-- 调查 -->
          <form v-else @submit.prevent="runSurvey">
            <label class="field">
              <span>{{ $t('step5.surveyQuestion') }}</span>
              <textarea v-model="surveyQuestion" rows="3" :placeholder="$t('step5.surveyExample')"></textarea>
            </label>
            <p class="under"><button type="button" class="link" @click="preparePremortem">{{ $t('step5.premortem') }}</button></p>
            <p v-if="peopleAvailable" class="summary">
              {{ $t('step5.willAnswer', { n: recipients.length, total: people.length }, recipients.length) }}
              {{ $t(surveyOptions.trim() ? 'step5.withOptions' : groupAnswers ? 'step5.ownWordsGrouped' : 'step5.ownWords') }}
              <button type="button" class="link" :aria-expanded="changing" @click="changing = !changing">{{ $t(changing ? 'common.showLess' : 'step5.change') }}</button>
            </p>
            <template v-if="changing && peopleAvailable">
              <label class="field">
                <span>{{ $t('step5.surveyOptions') }}</span>
                <textarea v-model="surveyOptions" rows="3" :placeholder="$t('plan.optionsExample')"></textarea>
              </label>
              <label v-if="!surveyOptions.trim()" class="pick">
                <input v-model="groupAnswers" type="checkbox" /> <span>{{ $t('step5.groupAnswers') }}</span>
              </label>
              <fieldset>
                <legend>{{ $t('step5.recipients', { count: recipients.length, total: people.length }) }}</legend>
                <GroupSelect v-model="recipientGroup" :people="people" :label="$t('step5.recipientGroup')" />
                <div class="links">
                  <button type="button" class="link" @click="recipients = people.map(person => person.id)">{{ $t('step5.selectAll') }}</button>
                  <button type="button" class="link" @click="recipients = []">{{ $t('step5.selectNone') }}</button>
                </div>
                <div class="recipients">
                  <label v-for="person in people" :key="person.id" class="pick">
                    <input v-model="recipients" type="checkbox" :value="person.id" /> <span>{{ person.name }}</span>
                  </label>
                </div>
              </fieldset>
            </template>
            <div class="action">
              <button type="submit" class="go" :disabled="surveying || !peopleAvailable || !surveyQuestion.trim() || recipients.length === 0">
                {{ $t(surveying ? 'step5.surveying' : 'step5.sendSurvey') }}
              </button>
            </div>
            <p class="note under">{{ $t('step5.surveyNote') }}</p>
          </form>
        </div>
      </section>

      <!-- 对话内容 -->
      <section v-if="view === 'one'" class="results" :aria-label="$t('step5.one')">
        <template v-if="!messages.length && sendingTo !== partner">
          <h2>{{ $t('step5.emptyTitle') }}</h2>
          <p class="note under">{{ $t('step5.emptyText') }}</p>
        </template>
        <div ref="messageList" aria-live="polite">
          <article v-for="(message, index) in messages" :key="index" class="message">
            <h3 :class="{ against: message.failed }">
              <FishMark v-if="message.role !== 'user' && partner !== AUTHOR" :stance="currentPerson?.stance" />
              {{ message.role === 'user' ? $t('step5.you') : partnerName }}
            </h3>
            <div class="prose" v-html="renderMarkdown(message.content)"></div>
          </article>
          <p v-if="sendingTo === partner" class="note message" role="status">{{ $t('step5.thinking', { name: partnerName }) }}</p>
        </div>
      </section>

      <!-- 调查结果 -->
      <section v-else class="results" :aria-label="$t('common.result')">
        <div v-if="answers.length" class="phone-only phone-top">
          <div class="modes">
            <button type="button" aria-pressed="false" @click="choose('one')">{{ $t('step5.one') }}</button>
            <button type="button" aria-pressed="true">{{ $t('step5.all') }}</button>
          </div>
          <a href="#ask">{{ $t('step5.askNew') }}</a>
        </div>
        <p v-if="surveying" class="note" role="status">{{ $t('step5.surveying') }}</p>
        <ProblemNote v-if="surveyError" :title="$t('step5.surveyFailed')">{{ surveyError }}</ProblemNote>

        <template v-if="answers.length">
          <h2 class="asked">{{ answeredQuestion }}</h2>
          <p class="note under">
            {{ $t('step5.lastSurvey', { n: answers.length }, answers.length) }}
            {{ counts.length ? $t('step5.chooseTheme') : '' }}
          </p>
          <GroupSelect v-model="answerGroup" :people="answers" />
          <ul v-if="counts.length" class="themes">
            <li v-for="(row, index) in counts" :key="row.label">
              <button type="button" :aria-pressed="openTheme === index" :disabled="!row.people.length" @click="openTheme = openTheme === index ? null : index">
                <span>{{ row.label }}</span>
                <span class="fishes"><FishMark v-for="answer in row.people.slice(0, MANY_FISH)" :key="answer.agent_id" :stance="answer.stance" /></span>
                <em>{{ $t('compare.people', { count: row.people.length, total: grouped.length }) }}</em>
              </button>
            </li>
          </ul>
          <p v-if="themes?.unsorted" class="note under">{{ $t('step5.unsorted', { count: themes.unsorted }) }}</p>

          <div class="block">
            <h3>{{ openTheme === null ? $t('step5.answers', { count: shownAnswers.length }) : counts[openTheme].label }}</h3>
            <article v-for="answer in shownAnswers" :key="answer.agent_id" class="say">
              <FishMark :stance="answer.stance" />
              <div>
                <h3>{{ answer.name }} <span>{{ about(answer) }}</span></h3>
                <p v-if="answer.choice"><b>{{ answer.choice }}</b></p>
                <ShortText :html="renderMarkdown(answer.text || $t('step5.noAnswer'))" />
              </div>
            </article>
          </div>
        </template>
        <template v-else-if="!surveying && loaded">
          <h2>{{ $t('step5.noSurveyTitle') }}</h2>
          <p class="note under">{{ $t('step5.noSurveyText') }}</p>
        </template>
      </section>
    </main>
  </WorkflowPage>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { chatWithReport, getReport } from '../api/report'
import {
  askPeople,
  getEnvStatus,
  getLastSurvey,
  getRunStatus,
  getSimulationConfig,
  getSimulationProfilesRealtime,
  startSimulation
} from '../api/simulation'
import { waitForTask } from '../api/work'
import { inGroup } from '../utils/groups'
import { renderMarkdown } from '../utils/markdown'
import FishMark from '../components/FishMark.vue'
import GroupSelect from '../components/GroupSelect.vue'
import ProblemNote from '../components/ProblemNote.vue'
import ShortText from '../components/ShortText.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { addLog } from '../store/log'
import { loadRun, run } from '../store/run'

const { t, locale } = useI18n()

const route = useRoute()
const router = useRouter()

const props = defineProps({ reportId: { type: String, required: true } })

const AUTHOR = 'author'

const MANY_FISH = 12

const simulationId = ref(null)
const loaded = ref(false)
const people = ref([])
const peopleAvailable = computed(() => run.peopleAvailable)
// 模拟关闭后只有报告作者还能回答
watch(peopleAvailable, (available) => {
  if (!available) partner.value = AUTHOR
})

// one: 与一个人对话；all: 向所有人提问。有调查结果时先显示结果
const preferredView = ref('one')
const view = computed(() => ['one', 'all'].includes(route.query.view) ? route.query.view : preferredView.value)

const partner = ref(AUTHOR)
const conversations = ref({})
const question = ref('')
const sendingTo = ref(null)
const messageList = ref(null)

const surveyQuestion = ref('')
const surveyOptions = ref('')
const answeredQuestion = ref('')
const options = ref([]) // 上一次调查的选项
const themes = ref(null)
const groupAnswers = ref(true)
const recipientGroup = ref('')
const answerGroup = ref('')
const openTheme = ref(null) // 只显示谈到该主题的回答
const changing = ref(false)
const canInvite = ref(false)
const inviting = ref(false)
const inviteError = ref('')
const recipients = ref([])
const answers = ref([])
const surveying = ref(false)
const surveyError = ref('')

const grouped = computed(() => answers.value.filter(answer => inGroup(answer, answerGroup.value)))
const shownAnswers = computed(() => openTheme.value === null ? grouped.value
  : grouped.value.filter(answer => counts.value[openTheme.value]?.people.includes(answer)))

// 选项或主题 -> 所选群体中的回答
const counts = computed(() => {
  if (themes.value) {
    return themes.value.themes
      .map(({ label, agent_ids }) => ({ label, people: grouped.value.filter(answer => agent_ids.includes(answer.agent_id)) }))
      .sort((a, b) => b.people.length - a.people.length)
  }
  if (!options.value.length) return []
  const chose = (choice) => grouped.value.filter(answer => answer.choice === choice)
  return [
    ...options.value.map(option => ({ label: option, people: chose(option) })),
    { label: unsure.value, people: chose(unsure.value) },
    { label: t('report.pollUnclear'), people: chose(null) }
  ]
})
watch(answerGroup, () => { openTheme.value = null })

// 服务器返回的"不知道"使用提问时的语言
const unsure = ref('')

const currentPerson = computed(() => people.value.find(person => person.id === partner.value))
const partnerName = computed(() => partner.value === AUTHOR ? t('step5.author') : currentPerson.value?.name)
const messages = computed(() => conversations.value[partner.value] || [])
const exampleKeys = computed(() => partner.value === AUTHOR
  ? ['authorExample1', 'authorExample2', 'authorExample3']
  : ['personExample1', 'personExample2', 'personExample3'])

const append = async (target, message) => {
  conversations.value[target] = [...(conversations.value[target] || []), message]
  await nextTick()
  messageList.value?.lastElementChild?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
}

const askAuthor = async (text, history) => {
  const { data } = await chatWithReport({
    simulation_id: simulationId.value,
    message: text,
    chat_history: history.slice(-10).map(({ role, content }) => ({ role, content }))
  })
  return data.response
}

const askPerson = async (id, text, history) => {
  let prompt = text
  if (history.length > 0) {
    // A Chinese wrapper around the history pulls the agent's reply into Chinese.
    const isZh = locale.value === 'zh'
    const lines = history.slice(-6).map(({ role, content }) => {
      const speaker = role === 'user' ? (isZh ? '提问者' : 'Interviewer') : (isZh ? '你' : 'You')
      return `${speaker}: ${content}`
    }).join('\n')
    prompt = isZh
      ? `以下是我们之前的对话：\n${lines}\n\n现在我的新问题是：${text}`
      : `Here is our conversation so far:\n${lines}\n\nMy new question is: ${text}`
  }
  const { data } = await askPeople(simulationId.value, { question: prompt, agent_ids: [id] })
  return data.answers[0].text
}

const send = async () => {
  const text = question.value.trim()
  if (!text || sendingTo.value !== null) return

  const target = partner.value
  const history = messages.value.filter(message => !message.failed)
  question.value = ''
  sendingTo.value = target
  await append(target, { role: 'user', content: text })
  try {
    const answer = target === AUTHOR ? await askAuthor(text, history) : await askPerson(target, text, history)
    if (!answer) throw new Error(t('step5.noAnswer'))
    await append(target, { role: 'assistant', content: answer })
  } catch (err) {
    addLog(t('log.sendFailed', { error: err.message }))
    await append(target, { role: 'assistant', content: t('step5.sendFailed', { error: err.message }), failed: true })
  } finally {
    sendingTo.value = null
  }
}

const showSurvey = (data) => {
  answeredQuestion.value = data.question
  options.value = data.options
  unsure.value = data.unsure
  themes.value = data.themes
  if (data.themes_error) surveyError.value = t('step5.groupingFailed', { error: data.themes_error })
  answerGroup.value = ''
  openTheme.value = null
  const byId = new Map(people.value.map(person => [person.id, person]))
  answers.value = data.answers.map(answer => {
    const { stance, type, profession } = byId.get(answer.agent_id) || {}
    return { ...answer, stance, type, profession }
  })
}

// 上一次调查；页面刷新时仍在进行的调查继续等待
const restoreSurvey = async (simulationId) => {
  try {
    const { data } = await getLastSurvey(simulationId)
    if (data.survey) {
      showSurvey(data.survey)
      preferredView.value = 'all'
    }
    if (!data.task_id) return
    preferredView.value = 'all'
    surveying.value = true
    showSurvey((await waitForTask(data.task_id)).data)
  } catch (err) {
    surveyError.value = t('step5.sendFailed', { error: err.message })
  } finally {
    surveying.value = false
  }
}

const runSurvey = async () => {
  surveying.value = true
  surveyError.value = ''
  const text = surveyQuestion.value.trim()
  try {
    const lines = surveyOptions.value.split('\n').map(line => line.trim()).filter(Boolean)
    const { data } = await askPeople(simulationId.value, {
      question: text,
      options: lines,
      agent_ids: [...recipients.value],
      group_answers: groupAnswers.value && lines.length === 0,
      keep: true
    })
    showSurvey(data)
  } catch (err) {
    surveyError.value = t('step5.sendFailed', { error: err.message })
    addLog(t('log.surveySendFailed', { error: err.message }))
  } finally {
    surveying.value = false
  }
}

const preparePremortem = () => {
  surveyQuestion.value = t('step5.premortemQuestion')
  surveyOptions.value = ''
  groupAnswers.value = true
  recipientGroup.value = ''
  recipients.value = people.value.map(person => person.id)
}

watch(recipientGroup, (key) => {
  recipients.value = people.value.filter(person => inGroup(person, key)).map(person => person.id)
})

// 恢复账号的记忆并重新打开环境；讨论已经结束，因此不会产生新的发言
const invite = async () => {
  inviting.value = true
  inviteError.value = ''
  try {
    await startSimulation({
      simulation_id: simulationId.value,
      platform: 'parallel',
      resume: true,
      only_questions: true,
      enable_graph_memory_update: true
    })
    while (active) {
      await new Promise(resolve => setTimeout(resolve, 2000))
      const { data } = await getRunStatus(simulationId.value)
      if (data.runner_status === 'failed') throw new Error(data.error)
      if ((await getEnvStatus({ simulation_id: simulationId.value })).data.env_alive) break
    }
    await loadPeople(simulationId.value)
  } catch (err) {
    addLog(err.message)
    inviteError.value = err.message
  } finally {
    inviting.value = false
  }
}

let active = true
onUnmounted(() => { active = false })

const loadPeople = async (simulationId) => {
  try {
    const [profiles, environment, config, status] = await Promise.all([
      getSimulationProfilesRealtime(simulationId),
      getEnvStatus({ simulation_id: simulationId }),
      getSimulationConfig(simulationId),
      getRunStatus(simulationId)
    ])
    // 中断的讨论应先在讨论页面继续
    canInvite.value = status.data.can_resume && status.data.runner_status === 'completed'
    const configs = new Map(config.data.agent_configs.map(agent => [agent.agent_id, agent]))
    const excluded = new Set(config.data.agent_configs.filter(agent => agent.excluded).map(agent => agent.agent_id))
    people.value = (profiles.data.profiles || [])
      .map((profile, id) => ({
        id, name: profile.name, profession: profile.profession, bio: profile.bio, stance: configs.get(id)?.stance, type: configs.get(id)?.entity_type
      }))
      .filter(person => !excluded.has(person.id))
      .sort((a, b) => a.name.localeCompare(b.name, locale.value))
    if (!recipients.value.length) recipients.value = people.value.map(person => person.id)
    run.peopleAvailable = environment.data.env_alive
  } catch (err) {
    addLog(t('log.loadProfilesFailed', { error: err.message }))
  }
}

const about = ({ profession, stance }) =>
  [profession, stance && t('step5.startedAs', { stance: t(`step2.stance_${stance}`) })].filter(Boolean).join(', ')
const partnerRow = (person) => [person.name, person.profession].filter(Boolean).join(', ')

const choose = (value) => router.replace({ query: { ...route.query, view: value } })

const loadError = ref('')
onMounted(async () => {
  try {
    const { data } = await getReport(props.reportId)
    if (!active) return
    simulationId.value = data.simulation_id
    await Promise.all([loadRun(simulationId.value), loadPeople(simulationId.value)])
    loaded.value = true
    await restoreSurvey(simulationId.value)
  } catch (err) {
    loadError.value = err.message
  }
})
</script>

<style scoped>
.under {
  margin-top: 12px;
}

.closed {
  margin-top: var(--s4);
}

.closed > * + * {
  margin-top: 12px;
}

.examples li {
  margin-top: 10px;
}

.summary {
  margin-top: var(--s4);
}

fieldset {
  margin-top: var(--s4);
  border: 0;
}

legend {
  font-weight: 700;
}

.recipients {
  max-height: 300px;
  margin-top: 12px;
  overflow-y: auto;
}

.message {
  margin-top: 36px;
}

.message:first-child {
  margin-top: 0;
}

.message .prose {
  margin-top: 6px;
}

.phone-top {
  margin-bottom: var(--s4);
}

.themes {
  margin-top: var(--s4);
  border-top: 1px solid var(--line);
}

.themes li {
  border-bottom: 1px solid var(--line);
}

.themes button {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 72px;
  gap: 4px 20px;
  align-items: center;
  width: 100%;
  min-height: 48px;
  padding: 11px 0;
  border: 0;
  background: none;
  line-height: 1.3;
  text-align: left;
}

.themes button:hover:not(:disabled) > :first-child {
  text-decoration: underline;
  text-underline-offset: 4px;
}

.themes button:disabled {
  color: var(--slate);
  cursor: default;
}

.themes button[aria-pressed='true'] {
  box-shadow: inset 0 -3px 0 var(--ink);
  font-weight: 700;
}

.fishes {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 5px;
  max-width: 240px;
}

.fishes .fish {
  width: 34px;
  height: 18px;
}

em {
  font-style: normal;
  font-weight: 700;
  text-align: right;
}

@media (max-width: 900px) {
  .themes button {
    grid-template-columns: minmax(0, 1fr) 72px;
  }

  .themes button > :first-child {
    grid-column: 1 / -1;
  }
}
</style>
