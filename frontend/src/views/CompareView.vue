<template>
  <WorkflowPage :step="0">
    <main v-if="error" class="page flow"><ProblemNote :title="$t('compare.failed')">{{ error }}</ProblemNote></main>
    <!-- 切换比较方式时保留正在进行的提问和已写的版本 -->
    <KeepAlive v-else-if="people">
      <QuickTest v-if="view === 'ask'" :simulationId="simulationId" :people="people" :posts="posts" :previous="previousTest" @result="previousTest = $event" />
      <VersionsCompare v-else :simulationId="simulationId" :posts="posts" />
    </KeepAlive>
  </WorkflowPage>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { compareVersions, getMessageTest, getSimulationConfig, getSimulationProfilesRealtime } from '../api/simulation'
import ProblemNote from '../components/ProblemNote.vue'
import QuickTest from '../components/QuickTest.vue'
import VersionsCompare from '../components/VersionsCompare.vue'
import WorkflowPage from '../components/WorkflowPage.vue'
import { loadRun } from '../store/run'

const props = defineProps({ simulationId: { type: String, required: true } })

const route = useRoute()
const people = ref(null) // 参加讨论的人物
const posts = ref([]) // 开场帖子: [{ content, author }]
const previousTest = ref({ result: null, task_id: null })
const preferredView = ref('ask')
const error = ref('')

const view = computed(() => ['ask', 'discussions'].includes(route.query.view) ? route.query.view : preferredView.value)

onMounted(async () => {
  loadRun(props.simulationId)
  try {
    const [profiles, config, test, comparison] = await Promise.all([
      getSimulationProfilesRealtime(props.simulationId),
      getSimulationConfig(props.simulationId),
      getMessageTest(props.simulationId),
      compareVersions(props.simulationId)
    ])
    previousTest.value = test.data
    // 默认打开已有结果的比较方式
    const discussed = comparison.data.versions.filter(version => version.statistics)
    if (!test.data.result && !test.data.task_id && discussed.length > 1) preferredView.value = 'discussions'

    const agents = new Map(config.data.agent_configs.map(agent => [agent.agent_id, agent]))
    const all = profiles.data.profiles
    posts.value = (config.data.event_config.initial_posts || [])
      .map(post => ({ content: post.content, author: all[post.poster_agent_id]?.name }))
    people.value = all
      .map((profile, id) => ({ id, name: profile.name, personaLength: profile.persona.length }))
      .filter(person => !agents.get(person.id)?.excluded)
  } catch (err) {
    error.value = err.message
  }
})
</script>
