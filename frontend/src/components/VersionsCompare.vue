<template>
  <main class="page" :class="{ 'results-first': versions.length > 1 }">
    <section id="new" class="you">
      <div class="stay">
        <h1>{{ $t('header.compare') }}</h1>
        <CompareModes current="discussions" />
        <p class="note how">{{ $t('plan.versionsText') }}</p>
        <form v-if="posts.length" @submit.prevent="create">
          <label class="field">
            <span>{{ $t('plan.versionName') }}</span>
            <input v-model="name" type="text" required :placeholder="$t('plan.versionNameExample')" />
          </label>
          <h3 class="posts">{{ $t('plan.firstPosts') }}</h3>
          <div v-for="(post, index) in shownPosts" :key="index" class="post">
            <label v-if="edited.has(index)">
              <b>{{ post.author }}</b>
              <textarea v-model="drafts[index]" rows="5" required></textarea>
            </label>
            <template v-else>
              <b>{{ post.author }}</b>
              <ShortText :text="drafts[index]" />
              <div class="links"><button type="button" class="link" @click="edited.add(index)">{{ $t('plan.changePost') }}</button></div>
            </template>
          </div>
          <button v-if="posts.length > shownPosts.length" type="button" class="link more" @click="allPosts = true">
            {{ $t('plan.otherPosts', { n: posts.length - shownPosts.length }) }}
          </button>
          <div class="action"><button type="submit" class="go" :disabled="creating">{{ $t('plan.createVersion') }}</button></div>
          <p class="note how">{{ $t('plan.afterCreating') }}</p>
        </form>
        <p v-else class="note how">{{ $t('plan.noFirstPosts') }}</p>
        <ProblemNote v-if="createError" :title="$t('plan.createFailed')">{{ createError }}</ProblemNote>
      </div>
    </section>

    <section class="results" :aria-label="$t('common.result')">
      <div v-if="versions.length > 1" class="phone-only phone-top">
        <CompareModes current="discussions" />
        <a href="#new">{{ $t('plan.newVersion') }}</a>
      </div>
      <ProblemNote v-if="error" :title="$t('compare.failed')">{{ error }}</ProblemNote>

      <template v-if="versions.length === 1">
        <h2>{{ $t('compare.oneVersion') }}</h2>
        <p class="note under">{{ $t('compare.oneVersionText') }}</p>
      </template>

      <template v-if="reference">
        <h2>{{ reference.question }}</h2>
        <p class="note under">{{ $t('compare.pollText') }}</p>
        <p v-if="notPolled.length" class="under">{{ $t('compare.notPolled', { names: notPolled.join(', ') }) }}</p>
        <p v-if="sameText" class="under">{{ $t('compare.sameText') }}</p>
        <div class="scroll">
          <table class="polls">
            <thead>
              <tr>
                <th></th>
                <td v-for="version in polled" :key="version.simulation_id" colspan="2">{{ label(version) }}</td>
              </tr>
              <tr>
                <th scope="col">{{ $t('compare.answer') }}</th>
                <template v-for="version in polled" :key="version.simulation_id">
                  <td class="first">{{ $t('compare.before') }}</td><td>{{ $t('compare.after') }}</td>
                </template>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in answered" :key="row.label">
                <th scope="row">{{ row.label }}</th>
                <template v-for="(cell, index) in row.cells" :key="index">
                  <td class="first">{{ cell.before }}</td><td :class="{ most: cell.after !== cell.before }">{{ cell.after }}</td>
                </template>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="unanswered.length" class="note under">{{ $t('compare.nobody', { answers: unanswered.join(', ') }) }}</p>

        <div v-if="changes.length" class="block">
          <h2>{{ $t('compare.whoChanged') }}</h2>
          <article v-for="person in changes" :key="person.name" class="say">
            <FishMark :stance="person.stance" />
            <div>
              <h3>{{ person.name }}</h3>
              <div v-for="change in person.changes" :key="change.version" class="change">
                <b>{{ change.version }}</b>
                <p>{{ $t('compare.changed', change) }}</p>
                <ShortText v-if="change.reason" :text="change.reason" :lines="2" class="note" />
              </div>
            </div>
          </article>
        </div>
        <p v-else class="under">{{ $t('compare.nobodyChanged') }}</p>
      </template>

      <div v-if="discussed.length" :class="{ block: reference }">
        <h2>{{ $t('compare.themesTitle') }}</h2>
        <template v-if="themes">
          <p class="note">{{ $t('compare.themesText') }}</p>
          <p v-if="themes.outdated" class="problem">{{ $t('compare.themesOutdated') }}</p>
          <p v-if="themes.themes.length === 0" class="under">{{ $t('compare.themesNone') }}</p>
          <template v-else>
            <GroupSelect v-model="group" :people="people" :label="$t('groups.count')" />
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th scope="col">{{ $t('compare.objection') }}</th>
                    <td v-for="version in counted" :key="version.simulation_id" class="wide">{{ label(version) }}</td>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="theme in themes.themes" :key="theme.label">
                    <th scope="row"><button type="button" class="link" @click="openTheme(theme)">{{ theme.label }}</button></th>
                    <td v-for="version in counted" :key="version.simulation_id" class="wide">
                      {{ $t('compare.people', {
                        count: new Set(said(theme, version).map(item => item.name)).size,
                        total: themes.speakers[version.simulation_id].filter(selected).length
                      }) }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
          <p v-if="themes.unsorted" class="note under">{{ $t('compare.themesUnsorted', { count: themes.unsorted }) }}</p>
        </template>
        <p class="under">
          <template v-if="!themes">{{ $t('compare.notCounted') }}</template>
          {{ ' ' }}<button type="button" class="link" :disabled="counting" @click="count">
            {{ $t(counting ? 'compare.counting' : themes ? 'compare.countAgain' : 'compare.count') }}
          </button>
        </p>
        <ProblemNote v-if="themesError" :title="$t('compare.countFailed')">{{ themesError }}</ProblemNote>
      </div>

      <div v-if="versions.length" class="block">
        <h2>{{ $t('plan.versionList') }}</h2>
        <ul>
          <li v-for="version in versions" :key="version.simulation_id">
            <h3>{{ label(version) }}</h3>
            <p v-if="!distinctPosts(version).length && version.name">{{ $t('compare.samePosts') }}</p>
            <ShortText v-for="post in distinctPosts(version)" :key="post" :text="post" :lines="2" />
            <p class="note">{{ version.statistics ? $t('compare.statistics', version.statistics) : $t('compare.notStarted') }}</p>
            <div class="links">
              <router-link v-if="version.report_id" :to="{ name: 'Report', params: { reportId: version.report_id } }">{{ $t('history.readReport') }}</router-link>
              <router-link v-if="version.statistics" :to="{ name: 'SimulationRun', params: { simulationId: version.simulation_id } }">{{ $t('step4.discussion') }}</router-link>
              <router-link v-else :to="{ name: 'Simulation', params: { simulationId: version.simulation_id } }">{{ $t('compare.prepare') }}</router-link>
            </div>
          </li>
        </ul>
        <p class="under"><button type="button" class="link" @click="usageDialog.showModal()">{{ $t('compare.usage') }}</button></p>
      </div>
    </section>

    <BaseDialog ref="themeDialog" :label="theme?.label">
      <template v-if="theme">
        <h2>{{ theme.label }}</h2>
        <template v-for="version in counted" :key="version.simulation_id">
          <div v-if="said(theme, version).length" class="said">
            <h3>{{ label(version) }}</h3>
            <p v-for="item in said(theme, version)" :key="item.number">
              <FishMark :stance="stanceOf(item.name)" /> <b>{{ item.name }}</b>: {{ item.text }}
            </p>
          </div>
        </template>
        <div class="links"><button type="button" class="link" @click="themeDialog.close()">{{ $t('common.close') }}</button></div>
      </template>
    </BaseDialog>

    <BaseDialog ref="usageDialog" :label="$t('compare.usage')">
      <h2>{{ $t('compare.usage') }}</h2>
      <TokenUsage v-if="versions.length" :key="versions.length" :simulationIds="versions.map(version => version.simulation_id)" :names="versions.map(label)" />
      <div class="links"><button type="button" class="link" @click="usageDialog.close()">{{ $t('common.close') }}</button></div>
    </BaseDialog>
  </main>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { compareVersions, countThemes, createVariant } from '../api/simulation'
import { inGroup } from '../utils/groups'
import BaseDialog from './BaseDialog.vue'
import CompareModes from './CompareModes.vue'
import FishMark from './FishMark.vue'
import GroupSelect from './GroupSelect.vue'
import ProblemNote from './ProblemNote.vue'
import ShortText from './ShortText.vue'
import TokenUsage from './TokenUsage.vue'

const FIRST_POSTS = 2

const props = defineProps({
  simulationId: { type: String, required: true },
  posts: { type: Array, required: true } // [{ content, author }]
})

const { t } = useI18n()
const versions = ref([])
const error = ref('')

const label = (version) => version.name || t('plan.original')
const discussed = computed(() => versions.value.filter(version => version.statistics))

// 新版本
const name = ref('')
const drafts = ref(props.posts.map(post => post.content))
const edited = reactive(new Set())
const allPosts = ref(false)
const creating = ref(false)
const createError = ref('')
const shownPosts = computed(() => allPosts.value ? props.posts : props.posts.slice(0, FIRST_POSTS))

const create = async () => {
  creating.value = true
  createError.value = ''
  try {
    await createVariant(props.simulationId, { name: name.value, posts: drafts.value })
    name.value = ''
    drafts.value = props.posts.map(post => post.content)
    edited.clear()
    await load()
  } catch (err) {
    createError.value = err.message
  } finally {
    creating.value = false
  }
}

// 讨论前后的答案。只有问题和选项都相同的版本才能放在同一张表里
const reference = computed(() => versions.value.find(version => version.poll)?.poll)
const optionNames = (poll) => JSON.stringify(poll.options.map(item => item.option))
const polled = computed(() => versions.value.filter(({ poll }) =>
  poll?.question === reference.value.question && optionNames(poll) === optionNames(reference.value)))
const notPolled = computed(() => versions.value.filter(version => !polled.value.includes(version)).map(label))

const sameText = computed(() => polled.value.length > 1 &&
  new Set(polled.value.map(version => JSON.stringify(version.posts))).size === 1)

const rows = computed(() => {
  const row = (text, pick) => ({ label: text, cells: polled.value.map(({ poll }) => pick(poll)) })
  return [
    ...reference.value.options.map((item, index) => row(item.option, poll => poll.options[index])),
    row(t('report.pollUnsure'), poll => poll.unsure),
    row(t('report.pollUnclear'), poll => poll.unclear)
  ]
})
const given = (row) => row.cells.some(cell => cell.before || cell.after)
const answered = computed(() => rows.value.filter(given))
const unanswered = computed(() => rows.value.filter(row => !given(row)).map(row => row.label))

const changes = computed(() => {
  const byName = new Map()
  for (const version of polled.value) {
    for (const { name: person, before, after, reason } of version.poll.changes) {
      if (!byName.has(person)) byName.set(person, { name: person, stance: stanceOf(person), changes: [] })
      byName.get(person).changes.push({ version: label(version), before, after, reason })
    }
  }
  return [...byName.values()]
})

// 反对意见
const themes = ref(null)
const theme = ref(null)
const themeDialog = ref(null)
const usageDialog = ref(null)
const counting = ref(false)
const themesError = ref('')
const group = ref('')
// 所有版本中的人物相同，名字也相同
const people = computed(() => [...new Map(
  versions.value.flatMap(version => version.people).map(person => [person.name, person])
).values()])
const personByName = (person) => people.value.find(item => item.name === person)
const stanceOf = (person) => personByName(person)?.stance
const counted = computed(() => versions.value.filter(version => version.simulation_id in themes.value.speakers))
const selected = (person) => inGroup(personByName(person), group.value)
const said = (item, version) => item.versions[version.simulation_id].statements.filter(({ name: person }) => selected(person))

const openTheme = (item) => {
  theme.value = item
  themeDialog.value.showModal()
}

const count = async () => {
  counting.value = true
  themesError.value = ''
  try {
    themes.value = (await countThemes(props.simulationId)).data
  } catch (err) {
    themesError.value = err.message
  } finally {
    counting.value = false
  }
}

// 只显示与原版不同的帖子；原版显示在其他版本中改动过的帖子
const distinctPosts = (version) => {
  const original = versions.value.find(item => !item.name) || versions.value[0]
  const others = version === original ? versions.value.filter(item => item !== original) : [original]
  const different = version.posts.filter(post => others.some(item => !item.posts.includes(post)))
  return version === original && !different.length ? version.posts.slice(0, 1) : different
}

const load = async () => {
  try {
    const { data } = await compareVersions(props.simulationId)
    versions.value = data.versions
    themes.value = data.themes
  } catch (err) {
    error.value = err.message
  }
}

onMounted(load)
</script>

<style scoped>
.how,
.more {
  margin-top: var(--s3);
}

.under {
  margin-top: 12px;
}

.phone-top {
  margin-bottom: var(--s4);
}

.posts {
  margin-top: var(--s4);
  font-size: 19px;
}

.post {
  margin-top: var(--s3);
}

.post .links {
  margin-top: 12px;
}

.post b {
  display: block;
}

.polls thead td {
  padding-left: 20px;
}

.polls td.first {
  width: 84px;
  padding-left: 26px;
}

td.wide {
  width: 104px;
  padding-left: 16px;
}

.change {
  margin-top: 8px;
}

.change p {
  margin-top: 0;
}

li {
  margin-top: var(--s4);
}

li .links {
  margin-top: var(--s2);
}

.said {
  margin-top: var(--s4);
}

@media (max-width: 900px) {
  .polls td.first {
    width: 56px;
    padding-left: 12px;
  }
}
</style>
