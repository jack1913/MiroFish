<template>
  <details class="token-usage" @toggle="load">
    <summary>{{ $t('usage.title') }}</summary>
    <p v-if="error" class="wf-problem" role="alert">{{ error }}</p>
    <p v-else-if="steps && !steps.length" class="wf-muted">{{ $t('usage.empty') }}</p>
    <template v-else-if="steps">
      <p class="wf-muted">{{ $t('usage.text') }}</p>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">{{ $t('usage.step') }}</th>
              <th scope="col">{{ $t('usage.model') }}</th>
              <th scope="col" class="number">{{ $t('usage.calls') }}</th>
              <th scope="col" class="number">{{ $t('usage.input') }}</th>
              <th scope="col" class="number">{{ $t('usage.output') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in steps" :key="row.step + row.model">
              <th scope="row">{{ $t(`usage.step_${row.step}`) }}</th>
              <td>{{ row.model }}</td>
              <td v-for="key in NUMBERS" :key="key" class="number">{{ format(row[key]) }}</td>
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colspan="2">{{ $t('usage.total') }}</th>
              <td v-for="key in NUMBERS" :key="key" class="number">{{ format(total(key)) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p v-if="total('unknown')" class="wf-muted">{{ $t('usage.unknown', { count: total('unknown') }) }}</p>
    </template>
  </details>
</template>

<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getTokenUsage } from '../api/simulation'

const props = defineProps({ simulationId: String })

const NUMBERS = ['calls', 'input', 'output']

const { locale } = useI18n()
const steps = ref(null)
const error = ref('')

const format = (number) => number.toLocaleString(locale.value)
const total = (key) => steps.value.reduce((sum, row) => sum + row[key], 0)

// 每次展开都重新读取，因为讨论和报告可能仍在进行
const load = async (event) => {
  if (!event.target.open) return
  try {
    const { data } = await getTokenUsage(props.simulationId)
    steps.value = data.steps
    error.value = ''
  } catch (err) {
    error.value = err.message
  }
}
</script>

<style scoped>
.token-usage {
  margin-top: 40px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

summary {
  width: fit-content;
  cursor: pointer;
}

.scroll {
  overflow-x: auto;
  margin-top: 12px;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 9px 12px 9px 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

.number {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
</style>
