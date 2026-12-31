<template>
  <div class="wf">
    <div class="wf-body">
      <h1>{{ $t('step5.title') }}</h1>
      <p class="wf-muted">
        {{ $t('step5.text') }}
        <router-link :to="{ name: 'Report', params: { reportId } }">{{ $t('step5.backToReport') }}</router-link>
      </p>

      <div v-if="peopleAvailable === false" class="wf-problem">
        <strong>{{ $t('step5.closedTitle') }}</strong>
        {{ $t('step5.closedText') }}
        <template v-if="canInvite">
          {{ $t('step5.inviteText') }}
          <button type="button" class="wf-link" :disabled="inviting" @click="invite">
            {{ $t(inviting ? 'step5.inviting' : 'step5.invite') }}
          </button>
        </template>
        <p v-if="inviteError" role="alert">{{ inviteError }}</p>
      </div>

      <div class="modes" role="group" :aria-label="$t('step5.title')">
        <button type="button" :aria-pressed="mode === 'chat'" @click="mode = 'chat'">{{ $t('step5.chat') }}</button>
        <button type="button" :aria-pressed="mode === 'survey'" :disabled="!peopleAvailable && !answers.length && !surveying" @click="mode = 'survey'">
          {{ $t('step5.survey') }}
        </button>
      </div>

      <!-- 对话 -->
      <section v-if="mode === 'chat'">
        <label class="field">
          <span>{{ $t('step5.partner') }}</span>
          <select v-model="partner">
            <option :value="AUTHOR">{{ $t('step5.author') }}</option>
            <optgroup v-if="peopleAvailable" :label="$t('step5.people')">
              <option v-for="person in people" :key="person.id" :value="person.id">{{ person.name }}</option>
            </optgroup>
          </select>
        </label>
        <p class="wf-muted">{{ partner === AUTHOR ? $t('step5.authorText') : currentPerson?.bio }}</p>

        <div ref="messageList" class="messages" aria-live="polite">
          <div v-for="(message, index) in messages" :key="index" :class="['message', message.role, { failed: message.failed }]">
            <strong>{{ message.role === 'user' ? $t('step5.you') : partnerName }}</strong>
            <div class="wf-prose" v-html="renderMarkdown(message.content)"></div>
          </div>
          <p v-if="sendingTo === partner" class="wf-muted" role="status">{{ $t('step5.thinking', { name: partnerName }) }}</p>
        </div>

        <ul v-if="messages.length === 0" class="examples">
          <li v-for="key in exampleKeys" :key="key">
            <button type="button" class="wf-link" @click="question = $t(`step5.${key}`)">{{ $t(`step5.${key}`) }}</button>
          </li>
        </ul>

        <form @submit.prevent="send">
          <label class="field">
            <textarea
              v-model="question"
              rows="3"
              :aria-label="$t('step5.question')"
              :placeholder="$t('step5.question')"
              @keydown.enter.exact.prevent="send"
            ></textarea>
          </label>
          <button type="submit" class="wf-button" :disabled="!question.trim() || sendingTo !== null">{{ $t('step5.send') }}</button>
        </form>
      </section>

      <!-- 调查 -->
      <section v-else>
        <button type="button" class="wf-link" @click="preparePremortem">{{ $t('step5.premortem') }}</button>
        <p class="wf-muted">{{ $t('step5.premortemText') }}</p>
        <form @submit.prevent="runSurvey">
          <label class="field">
            <span>{{ $t('step5.surveyQuestion') }}</span>
            <textarea v-model="surveyQuestion" rows="3" :placeholder="$t('step5.surveyExample')"></textarea>
          </label>
          <label class="field">
            <span>{{ $t('step5.surveyOptions') }}</span>
            <textarea v-model="surveyOptions" rows="3" :placeholder="$t('plan.optionsExample')"></textarea>
          </label>
          <label v-if="!surveyOptions.trim()" class="check">
            <input v-model="groupAnswers" type="checkbox" /> {{ $t('step5.groupAnswers') }}
          </label>

          <fieldset>
            <legend>{{ $t('step5.recipients', { count: recipients.length, total: people.length }) }}</legend>
            <button type="button" class="wf-link" @click="recipients = people.map(person => person.id)">{{ $t('step5.selectAll') }}</button>
            <button type="button" class="wf-link" @click="recipients = []">{{ $t('step5.selectNone') }}</button>
            <GroupSelect v-model="recipientGroup" :people="people" />
            <div class="recipients">
              <label v-for="person in people" :key="person.id">
                <input v-model="recipients" type="checkbox" :value="person.id" /> {{ person.name }}
              </label>
            </div>
          </fieldset>

          <button type="submit" class="wf-button" :disabled="surveying || !peopleAvailable || !surveyQuestion.trim() || recipients.length === 0">
            {{ surveying ? $t('step5.surveying') : $t('step5.sendSurvey') }}
          </button>
          <p class="wf-muted">{{ $t('step5.surveyNote') }}</p>
        </form>

        <p v-if="surveyError" class="wf-problem" role="alert">{{ surveyError }}</p>

        <template v-if="answers.length > 0">
          <h2>{{ $t('step5.answers', { count: answers.length }) }}</h2>
          <p>{{ answeredQuestion }}</p>
          <GroupSelect v-model="answerGroup" :people="answers" />
          <template v-if="counts.length">
            <table>
              <tbody>
                <tr v-for="row in counts" :key="row.option">
                  <th scope="row">{{ row.option }}</th>
                  <td>{{ row.count }}</td>
                </tr>
              </tbody>
            </table>
            <p class="wf-muted">{{ $t('step5.countCaution') }}</p>
            <p v-if="themes?.unsorted" class="wf-muted">{{ $t('step5.unsorted', { count: themes.unsorted }) }}</p>
          </template>
          <div v-for="answer in shownAnswers" :key="answer.agent_id" class="message">
            <strong>{{ answer.name }}<template v-if="answer.choice">: {{ answer.choice }}</template></strong>
            <div class="wf-prose" v-html="renderMarkdown(answer.text || $t('step5.noAnswer'))"></div>
          </div>
        </template>
      </section>

      <div v-if="peopleAvailable" class="finish">
        <p class="wf-muted">{{ $t('step5.finishText') }}</p>
        <button type="button" class="wf-link" :disabled="closing" @click="finish">{{ $t('step5.finish') }}</button>
      </div>

      <TokenUsage v-if="simulationId" :simulationId="simulationId" />
      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { chatWithReport } from '../api/report'
import {
  askPeople,
  closeSimulationEnv,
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
import GroupSelect from './GroupSelect.vue'
import TechnicalLog from './TechnicalLog.vue'
import TokenUsage from './TokenUsage.vue'

const { t, locale } = useI18n()

const props = defineProps({
  reportId: String,
  simulationId: String,
  systemLogs: Array
})

const emit = defineEmits(['add-log'])

const AUTHOR = 'author'

const mode = ref('chat')
const people = ref([])
const peopleAvailable = ref(null) // null: 尚未检查
const closing = ref(false)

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
const canInvite = ref(false)
const inviting = ref(false)
const inviteError = ref('')
const recipients = ref([])
const answers = ref([])
const surveying = ref(false)
const surveyError = ref('')

const shownAnswers = computed(() => answers.value.filter(answer => inGroup(answer, answerGroup.value)))

// 选项或主题 -> 所选群体中的人数
const counts = computed(() => {
  const shown = new Set(shownAnswers.value.map(answer => answer.agent_id))
  if (themes.value) {
    return themes.value.themes.map(({ label, agent_ids }) => ({
      option: label, count: agent_ids.filter(id => shown.has(id)).length
    }))
  }
  if (!options.value.length) return []
  const chose = (choice) => shownAnswers.value.filter(answer => answer.choice === choice).length
  return [
    ...options.value.map(option => ({ option, count: chose(option) })),
    { option: unsure.value, count: chose(unsure.value) },
    { option: t('report.pollUnclear'), count: chose(null) }
  ]
})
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
    simulation_id: props.simulationId,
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
  const { data } = await askPeople(props.simulationId, { question: prompt, agent_ids: [id] })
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
    emit('add-log', t('log.sendFailed', { error: err.message }))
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
  const byId = new Map(people.value.map(person => [person.id, person]))
  answers.value = data.answers.map(answer => {
    const { stance, type } = byId.get(answer.agent_id) || {}
    return { ...answer, stance, type }
  })
}

// 上一次调查；页面刷新时仍在进行的调查继续等待
const restoreSurvey = async (simulationId) => {
  try {
    const { data } = await getLastSurvey(simulationId)
    if (data.survey) showSurvey(data.survey)
    if (!data.task_id) return
    mode.value = 'survey'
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
    const { data } = await askPeople(props.simulationId, {
      question: text,
      options: lines,
      agent_ids: [...recipients.value],
      group_answers: groupAnswers.value && lines.length === 0,
      keep: true
    })
    showSurvey(data)
  } catch (err) {
    surveyError.value = t('step5.sendFailed', { error: err.message })
    emit('add-log', t('log.surveySendFailed', { error: err.message }))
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
      simulation_id: props.simulationId,
      platform: 'parallel',
      resume: true,
      only_questions: true,
      enable_graph_memory_update: true
    })
    while (active) {
      await new Promise(resolve => setTimeout(resolve, 2000))
      const { data } = await getRunStatus(props.simulationId)
      if (data.runner_status === 'failed') throw new Error(data.error)
      if ((await getEnvStatus({ simulation_id: props.simulationId })).data.env_alive) break
    }
    await loadPeople(props.simulationId)
  } catch (err) {
    emit('add-log', err.message)
    inviteError.value = err.message
  } finally {
    inviting.value = false
  }
}

let active = true
onUnmounted(() => { active = false })

const finish = async () => {
  closing.value = true
  try {
    await closeSimulationEnv({ simulation_id: props.simulationId })
    peopleAvailable.value = false
    partner.value = AUTHOR
    mode.value = 'chat'
  } catch (err) {
    emit('add-log', t('log.closeSimEnvException', { error: err.message }))
  } finally {
    closing.value = false
  }
}

const loadPeople = async (simulationId) => {
  try {
    const [profiles, environment, config, run] = await Promise.all([
      getSimulationProfilesRealtime(simulationId),
      getEnvStatus({ simulation_id: simulationId }),
      getSimulationConfig(simulationId),
      getRunStatus(simulationId)
    ])
    // 中断的讨论应先在讨论页面继续
    canInvite.value = run.data.can_resume && run.data.runner_status === 'completed'
    const configs = new Map(config.data.agent_configs.map(agent => [agent.agent_id, agent]))
    const excluded = new Set(config.data.agent_configs.filter(agent => agent.excluded).map(agent => agent.agent_id))
    people.value = (profiles.data.profiles || [])
      .map((profile, id) => ({
        id, name: profile.name, bio: profile.bio, stance: configs.get(id)?.stance, type: configs.get(id)?.entity_type
      }))
      .filter(person => !excluded.has(person.id))
      .sort((a, b) => a.name.localeCompare(b.name, locale.value))
    peopleAvailable.value = environment.data.env_alive
  } catch (err) {
    emit('add-log', t('log.loadProfilesFailed', { error: err.message }))
  }
}

watch(() => props.simulationId, async (simulationId) => {
  if (!simulationId) return
  await loadPeople(simulationId)
  await restoreSurvey(simulationId)
}, { immediate: true })
</script>

<style scoped>
.modes {
  display: flex;
  margin: 24px 0;
}

.modes button {
  padding: 9px 20px;
  border: 2px solid var(--ink);
  background: #FFF;
  color: inherit;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.modes button + button {
  border-left: 0;
}

.modes button[aria-pressed='true'] {
  background: var(--ink);
  color: #FFF;
}

.modes button:disabled {
  color: var(--muted);
  cursor: default;
}

table {
  margin: 12px 0;
  border-collapse: collapse;
}

th,
td {
  padding: 6px 24px 6px 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
}

.messages {
  margin: 20px 0;
}

.message {
  padding: 16px 0;
  border-top: 1px solid var(--line);
  overflow-wrap: anywhere;
}

.message.user {
  padding-inline: 16px;
  background: var(--surface);
}

.message.failed {
  color: var(--problem);
}

.examples {
  margin-bottom: 16px;
  list-style: none;
}

.examples li + li {
  margin-top: 6px;
}

.examples button {
  text-align: left;
}

.check {
  display: block;
  margin-bottom: 12px;
}

.check input {
  accent-color: #000;
}

fieldset {
  margin: 12px 0 20px;
  border: 0;
}

legend {
  font-weight: 600;
}

fieldset .wf-link {
  margin-right: 18px;
}

.recipients {
  max-height: 260px;
  margin-top: 10px;
  padding: 12px 14px;
  overflow-y: auto;
  border: 1px solid var(--line);
  columns: 220px;
}

.recipients label {
  display: block;
  padding: 3px 0;
  break-inside: avoid;
}

.recipients input {
  accent-color: #000;
}

form .wf-button + p {
  margin-top: 12px;
}

.finish {
  margin-top: 40px;
  padding-top: 20px;
  border-top: 1px solid var(--line);
}
</style>
