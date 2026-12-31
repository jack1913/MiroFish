<template>
  <section>
    <details :open="Boolean(result) || running">
      <summary>{{ $t('test.title') }}</summary>
      <p class="wf-muted">{{ $t('test.text') }}</p>
      <form @submit.prevent="start">
        <label v-for="(draft, index) in drafts" :key="index" class="field">
          <span>{{ $t('test.version', { letter: LETTERS[index] }) }}</span>
          <textarea v-model="drafts[index]" rows="4" required maxlength="3000"></textarea>
        </label>
        <div class="versions">
          <button v-if="drafts.length < LETTERS.length" type="button" class="wf-link" @click="drafts.push('')">
            {{ $t('test.add') }}
          </button>
          <button v-if="drafts.length > 2" type="button" class="wf-link" @click="drafts.pop()">{{ $t('test.remove') }}</button>
        </div>
        <button type="submit" class="wf-button" :disabled="running || drafts.some(draft => !draft.trim())">
          {{ running ? $t('test.running') : $t('test.start', { people: people.length, versions: drafts.length }) }}
        </button>
        <p class="wf-muted">{{ $t('test.calls', { tokens: tokens.toLocaleString(locale) }) }}</p>
      </form>
      <p v-if="error" class="wf-problem" role="alert">{{ error }}</p>

      <template v-if="result">
        <GroupSelect v-model="group" :people="asked" />
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">{{ $t('test.reaction') }}</th>
                <th v-for="(version, index) in result.versions" :key="index" scope="col" :title="version.text">
                  {{ $t('test.version', { letter: LETTERS[index] }) }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="decision in DECISIONS" :key="decision">
                <th scope="row">{{ $t(`test.${decision}`) }}</th>
                <td v-for="(version, index) in result.versions" :key="index">
                  {{ shown(version).filter(answer => answer.decision === decision).length }}
                </td>
              </tr>
              <tr v-if="!group && result.versions.some(version => version.failed)">
                <th scope="row">{{ $t('test.failed') }}</th>
                <td v-for="(version, index) in result.versions" :key="index">{{ version.failed }}</td>
              </tr>
            </tbody>
            <tbody v-if="result.themes?.length">
              <tr><th scope="rowgroup" :colspan="result.versions.length + 1" class="objections">{{ $t('test.objections') }}</th></tr>
              <tr v-for="theme in result.themes" :key="theme.label">
                <th scope="row">{{ theme.label }}</th>
                <td v-for="(ids, index) in theme.agent_ids" :key="index">
                  {{ shown(result.versions[index]).filter(answer => ids.includes(answer.agent_id)).length }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="result.themes_error" class="wf-problem">{{ $t('test.themesFailed', { error: result.themes_error }) }}</p>
        <p v-if="result.unsorted" class="wf-muted">{{ $t('step5.unsorted', { count: result.unsorted }) }}</p>
        <p class="wf-muted">{{ $t('test.caution') }}</p>
        <details v-for="(version, index) in result.versions" :key="index" class="answers">
          <summary>{{ $t('test.answers', { letter: LETTERS[index] }) }}</summary>
          <blockquote>{{ version.text }}</blockquote>
          <p v-for="answer in shown(version)" :key="answer.agent_id">
            <strong>{{ answer.name }}: {{ $t(`test.${answer.decision}`) }}.</strong>
            {{ answer.reason }}
            <span v-if="answer.missing" class="wf-muted">{{ $t('test.missing', { text: answer.missing }) }}</span>
          </p>
        </details>
      </template>
    </details>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getMessageTest, testMessages } from '../api/simulation'
import { waitForTask } from '../api/work'
import { inGroup } from '../utils/groups'
import GroupSelect from './GroupSelect.vue'

const { locale } = useI18n()

const props = defineProps({
  simulationId: { type: String, required: true },
  // 参加讨论的人物: [{ id, name, personaLength }]
  people: { type: Array, required: true },
  posts: { type: Array, required: true }
})

const LETTERS = ['A', 'B', 'C', 'D']
const DECISIONS = ['accept', 'ask', 'refuse', 'ignore']

const drafts = ref([props.posts[0] || '', ''])
const result = ref(null)
const running = ref(false)
const error = ref('')
const group = ref('')

// 每次提问读取说明、人物和一个版本，写约 200 个 token；归类反对意见再读一遍回答
const tokens = computed(() => {
  const personas = props.people.reduce((sum, person) => sum + person.personaLength, 0) / 3
  const versions = drafts.value.reduce((sum, draft) => sum + draft.length, 0) / 3
  const answers = props.people.length * drafts.value.length
  const total = personas * drafts.value.length + versions * props.people.length + answers * 1000
  return Math.ceil(total / 1000) * 1000
})

const asked = computed(() => [...new Map(
  result.value.versions.flatMap(version => version.answers).map(answer => [answer.agent_id, answer])
).values()])
const shown = (version) => version.answers.filter(answer => inGroup(answer, group.value))

const show = async (request) => {
  running.value = true
  error.value = ''
  try {
    result.value = (await request).data
    group.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    running.value = false
  }
}

const start = () => show(testMessages(props.simulationId, {
  versions: drafts.value, agent_ids: props.people.map(person => person.id)
}))

onMounted(async () => {
  try {
    const { data } = await getMessageTest(props.simulationId)
    result.value = data.result
    if (data.result) drafts.value = data.result.versions.map(version => version.text)
    if (data.task_id) await show(waitForTask(data.task_id))
  } catch (err) {
    error.value = err.message
  }
})
</script>

<style scoped>
.versions {
  display: flex;
  gap: 18px;
  margin-bottom: 14px;
}

form .wf-button + p {
  margin-top: 10px;
}

.scroll {
  overflow-x: auto;
  margin: 12px 0;
}

table {
  min-width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 8px 18px 8px 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

tbody th {
  font-weight: 400;
}

tbody .objections {
  padding-top: 20px;
  font-weight: 600;
}

.answers {
  margin-top: 12px;
}

.answers p,
blockquote {
  margin-top: 12px;
}

blockquote {
  padding-left: 14px;
  border-left: 3px solid var(--line);
  white-space: pre-line;
}
</style>
