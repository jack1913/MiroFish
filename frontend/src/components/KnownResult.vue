<template>
  <details :open="Boolean(result)">
    <summary>{{ $t('known.title') }}</summary>
    <p class="note">{{ $t('known.text') }}</p>
    <form @submit.prevent="check">
      <label class="field">
        <span>{{ $t('known.outcomes') }}</span>
        <textarea v-model="outcomes" rows="6" :placeholder="$t('known.example')"></textarea>
      </label>
      <div class="action"><button type="submit" class="go" :disabled="checking || !outcomes.trim()">
        {{ $t(checking ? 'known.checking' : 'known.check') }}
      </button></div>
    </form>
    <ProblemNote v-if="error" :title="$t('known.failed')">{{ error }}</ProblemNote>

    <template v-if="result">
      <p><strong>{{ $t('known.summary', {
        found: count(item => item.statements.length),
        baseline: count(item => item.baseline.length),
        total: result.outcomes.length
      }) }}</strong></p>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">{{ $t('known.happened') }}</th>
              <th scope="col">{{ $t('known.simulation') }}</th>
              <th scope="col">{{ $t('known.plainAnswer') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in result.outcomes" :key="item.text">
              <th scope="row">{{ item.text }}</th>
              <td>
                <template v-if="!item.statements.length">–</template>
                <details v-else>
                  <summary>{{ [...new Set(item.statements.map(statement => statement.name))].join(', ') }}</summary>
                  <p v-for="statement in item.statements" :key="statement.number">
                    <strong>{{ statement.name }}</strong>: {{ statement.text }}
                  </p>
                </details>
              </td>
              <td>{{ item.baseline.join(' ') || '–' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <template v-if="result.not_happened.length">
        <p>{{ $t('known.notHappened') }}</p>
        <ul>
          <li v-for="label in result.not_happened" :key="label">{{ label }}</li>
        </ul>
      </template>
      <p v-if="result.unsorted" class="note">{{ $t('compare.themesUnsorted', { count: result.unsorted }) }}</p>
      <p class="note">{{ $t('known.caution') }}</p>
    </template>
  </details>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { checkKnownResult, getKnownResult } from '../api/simulation'
import ProblemNote from './ProblemNote.vue'

const props = defineProps({ simulationId: { type: String, required: true } })

const outcomes = ref('')
const result = ref(null)
const checking = ref(false)
const error = ref('')

const count = (found) => result.value.outcomes.filter(found).length

const check = async () => {
  checking.value = true
  error.value = ''
  try {
    result.value = (await checkKnownResult(props.simulationId, outcomes.value.split('\n'))).data
  } catch (err) {
    error.value = err.message
  } finally {
    checking.value = false
  }
}

onMounted(async () => {
  try {
    result.value = (await getKnownResult(props.simulationId)).data
    if (result.value) outcomes.value = result.value.outcomes.map(item => item.text).join('\n')
  } catch (err) {
    error.value = err.message
  }
})
</script>

<style scoped>
summary {
  width: fit-content;
  color: var(--fish);
  text-decoration: underline;
  text-underline-offset: 4px;
  cursor: pointer;
}

p,
ul {
  margin-top: 12px;
}

ul {
  padding-left: 1.3em;
  list-style: disc;
}

table {
  min-width: 520px;
}

th,
td {
  width: 33%;
  padding-right: 16px;
  color: inherit;
  text-align: left;
  vertical-align: top;
}
</style>
