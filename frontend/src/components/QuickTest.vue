<template>
  <main class="page" :class="{ 'results-first': result }">
    <section id="ask" class="you">
      <div class="stay">
        <h1>{{ $t('header.compare') }}</h1>
        <CompareModes current="ask" />
        <p class="note how">{{ $t('test.text') }} {{ $t('test.calls', { tokens: compact(tokens) }) }}</p>
        <form @submit.prevent="start">
          <label v-for="(draft, index) in drafts" :key="index" class="field">
            <span>{{ $t('test.version', { letter: LETTERS[index] }) }}</span>
            <textarea v-model="drafts[index]" rows="4" required maxlength="3000"></textarea>
          </label>
          <div class="links">
            <button v-if="drafts.length < LETTERS.length" type="button" class="link" @click="drafts.push('')">
              {{ $t(drafts.length === 2 ? 'test.weak' : 'test.add', { letter: LETTERS[drafts.length] }) }}
            </button>
            <button v-if="drafts.length > 2" type="button" class="link" @click="drafts.pop()">{{ $t('test.remove') }}</button>
          </div>
          <p v-if="drafts.length === 2" class="note">{{ $t('test.weakText') }}</p>
          <div class="action">
            <button type="submit" class="go" :disabled="running || drafts.some(draft => !draft.trim())">
              {{ running ? $t('test.running') : $t('test.start', { n: people.length }, people.length) }}
            </button>
          </div>
        </form>
        <ProblemNote v-if="error" :title="$t('test.askFailed')">{{ error }}</ProblemNote>
      </div>
    </section>

    <section class="results" :aria-label="$t('common.result')">
      <template v-if="result">
        <div class="phone-only phone-top">
          <CompareModes current="ask" />
          <a href="#ask">{{ $t('test.askAgain') }}</a>
        </div>
        <p v-if="running" class="note" role="status">{{ $t('test.running') }} {{ $t('test.keepsRunning') }}</p>

        <h2>{{ heading }}</h2>
        <p class="note under">{{ $t('test.caution') }}</p>
        <p v-if="incomplete.length" class="note under">{{ $t('test.incomplete', { names: incomplete.map(person => person.name).join(', ') }) }}</p>

        <div class="reactions">
          <GroupSelect v-model="group" :people="asked" :label="$t('groups.count')" />
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">{{ $t('test.reaction') }}</th>
                  <td v-for="(version, index) in result.versions" :key="index">{{ LETTERS[index] }}</td>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in reactions" :key="row.label">
                  <th scope="row">{{ row.label }}</th>
                  <td v-for="(count, index) in row.counts" :key="index">{{ count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <article v-for="person in shownPeople" :key="person.agent_id" class="person">
          <FishMark :stance="person.stance" />
          <h3>{{ person.name }} <span v-if="person.type" class="note">{{ typeLabel(person.type) }}</span></h3>
          <div class="answers" :class="{ stacked: result.versions.length > 2 }">
            <div v-for="(answer, index) in person.answers" :key="index">
              <b>{{ LETTERS[index] }}: {{ answer ? lower($t(`test.${answer.decision}`)) : $t('test.failed') }}</b>
              <ShortText v-if="answer" :text="[answer.reason, answer.missing && $t('test.missing', { text: answer.missing })].filter(Boolean).join('\n')" />
            </div>
          </div>
        </article>
        <p v-if="different.length && chosen.length > different.length" class="same">
          <template v-if="!showSame && same.length">{{ $t('test.same', { names: same.map(person => person.name).join(', ') }) }}</template>
          {{ ' ' }}<button type="button" class="link" @click="showSame = !showSame">{{ $t(showSame ? 'test.hideSame' : 'test.showSame') }}</button>
        </p>

        <div v-if="objections.length" class="block">
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">{{ $t('test.objections') }}</th>
                  <td v-for="(version, index) in result.versions" :key="index">{{ LETTERS[index] }}</td>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in objections" :key="row.label">
                  <th scope="row">{{ row.label }}</th>
                  <td v-for="(count, index) in row.counts" :key="index">{{ count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-if="result.unsorted" class="note under">{{ $t('step5.unsorted', { count: result.unsorted }) }}</p>
        </div>
        <ProblemNote v-if="result.themes_error" :title="$t('test.themesFailed')">{{ result.themes_error }}</ProblemNote>
      </template>

      <template v-else>
        <h2>{{ $t(running ? 'test.running' : 'test.emptyTitle') }}</h2>
        <p class="note under">{{ $t(running ? 'test.keepsRunning' : 'test.emptyText') }}</p>
      </template>
    </section>
  </main>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { testMessages } from '../api/simulation'
import { waitForTask } from '../api/work'
import { inGroup, typeLabel } from '../utils/groups'
import { useNumbers } from '../utils/numbers'
import CompareModes from './CompareModes.vue'
import FishMark from './FishMark.vue'
import GroupSelect from './GroupSelect.vue'
import ProblemNote from './ProblemNote.vue'
import ShortText from './ShortText.vue'

const { t } = useI18n()
const { compact } = useNumbers()

const props = defineProps({
  simulationId: { type: String, required: true },
  // 参加讨论的人物: [{ id, name, personaLength }]
  people: { type: Array, required: true },
  posts: { type: Array, required: true },
  // 上一次比较，以及仍在进行的比较: { task_id, result }
  previous: { type: Object, required: true }
})

const emit = defineEmits(['result'])

const LETTERS = ['A', 'B', 'C', 'D']
const DECISIONS = ['accept', 'ask', 'refuse', 'ignore']

const result = computed(() => props.previous.result)
const drafts = ref(result.value?.versions.map(version => version.text) || [props.posts[0]?.content || '', ''])
const running = ref(false)
const error = ref('')
const group = ref('')
const showSame = ref(false)

const lower = (text) => text.charAt(0).toLocaleLowerCase() + text.slice(1)

// 每次提问读取说明、人物和一个版本，写约 200 个 token；归类反对意见再读一遍回答
const tokens = computed(() => {
  const personas = props.people.reduce((sum, person) => sum + person.personaLength, 0) / 3
  const versions = drafts.value.reduce((sum, draft) => sum + draft.length, 0) / 3
  const answers = props.people.length * drafts.value.length
  return personas * drafts.value.length + versions * props.people.length + answers * 1000
})

// 每个人对每个版本的回答；没有可用回答时为 undefined
const asked = computed(() => {
  const people = new Map(result.value.versions.flatMap(version => version.answers).map(answer => [answer.agent_id, answer]))
  return [...people.values()].map(({ agent_id, name, stance, type }) => ({
    agent_id, name, stance, type,
    answers: result.value.versions.map(version => version.answers.find(answer => answer.agent_id === agent_id))
  }))
})
// 只有对每个版本都有回答的人才能比较
const chosen = computed(() => asked.value.filter(person => inGroup(person, group.value)))
const comparable = computed(() => chosen.value.filter(person => person.answers.every(Boolean)))
const incomplete = computed(() => chosen.value.filter(person => !person.answers.every(Boolean)))
const differs = (person) => new Set(person.answers.map(answer => answer.decision)).size > 1
const different = computed(() => comparable.value.filter(differs))
const same = computed(() => comparable.value.filter(person => !differs(person)))
const shownPeople = computed(() =>
  showSame.value || !different.value.length ? [...different.value, ...same.value, ...incomplete.value] : different.value)

const heading = computed(() => {
  const n = different.value.length
  const total = comparable.value.length
  if (total === 0) return t('test.notComparable')
  if (n === 0) return t('test.noDifference')
  return t(result.value.versions.length === 2 ? 'test.different' : 'test.differentMany', { n, total })
})

const shown = (version) => version.answers.filter(answer => inGroup(answer, group.value))

const reactions = computed(() => {
  const rows = DECISIONS.map(decision => ({
    label: t(`test.${decision}`),
    counts: result.value.versions.map(version => shown(version).filter(answer => answer.decision === decision).length)
  }))
  if (!group.value && result.value.versions.some(version => version.failed)) {
    rows.push({ label: t('test.failed'), counts: result.value.versions.map(version => version.failed || 0) })
  }
  return rows
})
const objections = computed(() => (result.value.themes || []).map(theme => ({
  label: theme.label,
  counts: theme.agent_ids.map((ids, index) =>
    shown(result.value.versions[index]).filter(answer => ids.includes(answer.agent_id)).length)
})))

const show = async (request) => {
  running.value = true
  error.value = ''
  try {
    const { data } = await request
    group.value = ''
    showSame.value = false
    emit('result', { result: data, task_id: null })
  } catch (err) {
    error.value = err.message
  } finally {
    running.value = false
  }
}

const start = () => show(testMessages(props.simulationId, {
  versions: drafts.value, agent_ids: props.people.map(person => person.id)
}))

onMounted(() => {
  if (props.previous.task_id) show(waitForTask(props.previous.task_id))
})
</script>

<style scoped>
.how {
  margin-top: var(--s3);
}

.under {
  margin-top: 12px;
}

.phone-top {
  margin-bottom: var(--s4);
}

.person {
  display: grid;
  grid-template-columns: 38px minmax(0, 1fr);
  gap: 4px 24px;
  margin-top: var(--s5);
}

.person h3 .note {
  margin-left: var(--s2);
  font-weight: 400;
}

.reactions {
  margin-bottom: var(--s6);
}

.person > .fish {
  margin-top: 3px;
}

.answers {
  display: grid;
  grid-column: 2;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 32px;
  font-size: 18px;
  line-height: 1.4;
}

.answers.stacked {
  grid-template-columns: minmax(0, 1fr);
}

.same {
  margin: var(--s4) 0 0 62px;
}

@media (max-width: 900px) {
  .person {
    grid-template-columns: 32px minmax(0, 1fr);
    gap: 4px 10px;
  }

  .answers {
    grid-template-columns: minmax(0, 1fr);
  }

  .same {
    margin-left: 0;
  }
}
</style>
