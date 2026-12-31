<template>
  <details class="known-result">
    <summary>{{ $t('known.title') }}</summary>
    <p class="wf-muted">{{ $t('known.text') }}</p>
    <form @submit.prevent="check">
      <label class="field">
        <span>{{ $t('known.outcomes') }}</span>
        <textarea v-model="outcomes" rows="6" :placeholder="$t('known.example')"></textarea>
      </label>
      <button type="submit" class="wf-button" :disabled="checking || !outcomes.trim()">
        {{ $t(checking ? 'known.checking' : 'known.check') }}
      </button>
    </form>
    <p v-if="error" class="wf-problem" role="alert">{{ error }}</p>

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
      <p v-if="result.unsorted" class="wf-muted">{{ $t('compare.themesUnsorted', { count: result.unsorted }) }}</p>
      <p class="wf-muted">{{ $t('known.caution') }}</p>
    </template>
  </details>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { checkKnownResult, getKnownResult } from '../api/simulation'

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
.known-result {
  margin-top: 40px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

summary {
  width: fit-content;
  cursor: pointer;
}

p,
form,
ul {
  margin-top: 12px;
}

ul {
  padding-left: 1.3em;
}

.scroll {
  overflow-x: auto;
  margin-top: 12px;
}

table {
  width: 100%;
  min-width: 520px;
  border-collapse: collapse;
}

th,
td {
  width: 33%;
  padding: 9px 12px 9px 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}
</style>
