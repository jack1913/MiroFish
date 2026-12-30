<template>
  <section>
    <details>
      <summary>{{ $t('plan.versionsTitle') }}</summary>
      <p class="wf-muted">{{ $t('plan.versionsText') }}</p>
      <form @submit.prevent="create">
        <label class="field">
          <span>{{ $t('plan.versionName') }}</span>
          <input v-model="name" type="text" required :placeholder="$t('plan.versionNameExample')" />
        </label>
        <label v-for="(post, index) in drafts" :key="index" class="field">
          <span>{{ $t('plan.versionPost', { name: posts[index].author }) }}</span>
          <textarea v-model="drafts[index]" rows="4" required></textarea>
        </label>
        <button type="submit" class="wf-button" :disabled="creating">{{ $t('plan.createVersion') }}</button>
      </form>
      <p v-if="error" class="wf-problem" role="alert">{{ error }}</p>
    </details>

    <template v-if="versions.length > 1">
      <h2>{{ $t('plan.versionList') }}</h2>
      <ul>
        <li v-for="version in versions" :key="version.simulation_id">
          <span v-if="version.simulation_id === simulationId">{{ $t('plan.thisVersion', { name: label(version) }) }}</span>
          <!-- 整页加载：流程页面不会在切换模拟时重新读取数据 -->
          <a v-else :href="href(version)">{{ label(version) }}</a>
        </li>
      </ul>
      <router-link :to="{ name: 'Compare', params: { simulationId } }">{{ $t('plan.compare') }}</router-link>
    </template>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { compareVersions, createVariant } from '../api/simulation'

const { t } = useI18n()
const router = useRouter()

const props = defineProps({
  simulationId: { type: String, required: true },
  posts: { type: Array, required: true },
  // 复制之前保存当前的设置，使所有版本使用相同的设置
  beforeCreate: { type: Function, required: true }
})

const name = ref('')
const drafts = ref(props.posts.map(post => post.content))
const versions = ref([])
const creating = ref(false)
const error = ref('')

const label = (version) => version.name || t('plan.original')
const href = (version) => router.resolve({
  name: 'Simulation', params: { simulationId: version.simulation_id }
}).href

const load = async () => {
  try {
    const { data } = await compareVersions(props.simulationId)
    versions.value = data.versions
  } catch (err) {
    error.value = err.message
  }
}

const create = async () => {
  creating.value = true
  error.value = ''
  try {
    await props.beforeCreate()
    await createVariant(props.simulationId, { name: name.value, posts: drafts.value })
    name.value = ''
    drafts.value = props.posts.map(post => post.content)
    await load()
  } catch (err) {
    error.value = err.message
  } finally {
    creating.value = false
  }
}

onMounted(load)
</script>

<style scoped>
ul {
  margin: 0 0 12px;
  list-style: none;
}

li {
  padding: 6px 0;
}

.wf-button {
  margin-top: 4px;
}
</style>
