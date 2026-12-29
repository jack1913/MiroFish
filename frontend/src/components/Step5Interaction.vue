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
      </div>

      <div class="modes" role="group" :aria-label="$t('step5.title')">
        <button type="button" :aria-pressed="mode === 'chat'" @click="mode = 'chat'">{{ $t('step5.chat') }}</button>
        <button type="button" :aria-pressed="mode === 'survey'" :disabled="!peopleAvailable" @click="mode = 'survey'">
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
          <textarea
            v-model="question"
            rows="3"
            :aria-label="$t('step5.question')"
            :placeholder="$t('step5.question')"
            @keydown.enter.exact.prevent="send"
          ></textarea>
          <button type="submit" class="wf-button" :disabled="!question.trim() || sendingTo !== null">{{ $t('step5.send') }}</button>
        </form>
      </section>

      <!-- 调查 -->
      <section v-else>
        <form @submit.prevent="runSurvey">
          <label class="field">
            <span>{{ $t('step5.surveyQuestion') }}</span>
            <textarea v-model="surveyQuestion" rows="3" :placeholder="$t('step5.surveyExample')"></textarea>
          </label>

          <fieldset>
            <legend>{{ $t('step5.recipients', { count: recipients.length, total: people.length }) }}</legend>
            <button type="button" class="wf-link" @click="recipients = people.map(person => person.id)">{{ $t('step5.selectAll') }}</button>
            <button type="button" class="wf-link" @click="recipients = []">{{ $t('step5.selectNone') }}</button>
            <div class="recipients">
              <label v-for="person in people" :key="person.id">
                <input v-model="recipients" type="checkbox" :value="person.id" /> {{ person.name }}
              </label>
            </div>
          </fieldset>

          <button type="submit" class="wf-button" :disabled="surveying || !surveyQuestion.trim() || recipients.length === 0">
            {{ surveying ? $t('step5.surveying') : $t('step5.sendSurvey') }}
          </button>
          <p class="wf-muted">{{ $t('step5.surveyNote') }}</p>
        </form>

        <p v-if="surveyError" class="wf-problem" role="alert">{{ surveyError }}</p>

        <template v-if="answers.length > 0">
          <h2>{{ $t('step5.answers', { count: answers.length }) }}</h2>
          <p>{{ answeredQuestion }}</p>
          <div v-for="answer in answers" :key="answer.id" class="message">
            <strong>{{ answer.name }}</strong>
            <div class="wf-prose" v-html="renderMarkdown(answer.text)"></div>
          </div>
        </template>
      </section>

      <div v-if="peopleAvailable" class="finish">
        <p class="wf-muted">{{ $t('step5.finishText') }}</p>
        <button type="button" class="wf-link" :disabled="closing" @click="finish">{{ $t('step5.finish') }}</button>
      </div>

      <TechnicalLog :logs="systemLogs" />
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { chatWithReport } from '../api/report'
import {
  closeSimulationEnv,
  getEnvStatus,
  getSimulationProfilesRealtime,
  interviewAgents
} from '../api/simulation'
import { renderMarkdown } from '../utils/markdown'
import TechnicalLog from './TechnicalLog.vue'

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
const answeredQuestion = ref('')
const recipients = ref([])
const answers = ref([])
const surveying = ref(false)
const surveyError = ref('')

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

/** 每个人在两个平台上都会回答；与之前一样优先使用 reddit 的回答 */
const readAnswer = (data, id) => {
  const results = data.result?.results || {}
  return (results[`reddit_${id}`] || results[`twitter_${id}`])?.response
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
  const { data } = await interviewAgents({
    simulation_id: props.simulationId,
    interviews: [{ agent_id: id, prompt }]
  })
  return readAnswer(data, id)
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

const runSurvey = async () => {
  surveying.value = true
  surveyError.value = ''
  const text = surveyQuestion.value.trim()
  const ids = [...recipients.value]
  try {
    const { data } = await interviewAgents({
      simulation_id: props.simulationId,
      interviews: ids.map(id => ({ agent_id: id, prompt: text }))
    })
    answeredQuestion.value = text
    answers.value = ids.map(id => ({
      id,
      name: people.value.find(person => person.id === id).name,
      text: readAnswer(data, id) || t('step5.noAnswer')
    }))
  } catch (err) {
    surveyError.value = t('step5.sendFailed', { error: err.message })
    emit('add-log', t('log.surveySendFailed', { error: err.message }))
  } finally {
    surveying.value = false
  }
}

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
    const [profiles, environment] = await Promise.all([
      getSimulationProfilesRealtime(simulationId),
      getEnvStatus({ simulation_id: simulationId })
    ])
    people.value = (profiles.data.profiles || [])
      .map((profile, id) => ({ id, name: profile.name, bio: profile.bio }))
      .sort((a, b) => a.name.localeCompare(b.name, locale.value))
    peopleAvailable.value = environment.data.env_alive
  } catch (err) {
    emit('add-log', t('log.loadProfilesFailed', { error: err.message }))
  }
}

watch(() => props.simulationId, (simulationId) => {
  if (simulationId) loadPeople(simulationId)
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

.field > span {
  display: block;
  margin-bottom: 6px;
  font-weight: 600;
}

select,
textarea {
  display: block;
  width: 100%;
  margin-bottom: 12px;
  padding: 11px 14px;
  border: 2px solid #8C8C8C;
  border-radius: 0;
  background: #FFF;
  color: inherit;
  font: inherit;
}

textarea {
  resize: vertical;
}

:is(select, textarea):focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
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
