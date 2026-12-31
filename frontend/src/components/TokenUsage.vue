<template>
  <p v-if="error" class="problem" role="alert">{{ error }}</p>
  <p v-else-if="rows && !rows.length" class="note">{{ $t('usage.empty') }}</p>
  <template v-else-if="rows">
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">{{ $t('usage.step') }}</th>
            <th v-if="named" scope="col">{{ $t('usage.version') }}</th>
            <th scope="col">{{ $t('usage.model') }}</th>
            <td v-for="key in NUMBERS" :key="key">{{ $t(`usage.${key}`) }}</td>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.version + row.step + row.model">
            <th scope="row">{{ $t(`usage.step_${row.step}`) }}</th>
            <th v-if="named">{{ row.version }}</th>
            <th>{{ row.model }}</th>
            <td v-for="key in NUMBERS" :key="key">{{ format(row[key]) }}</td>
          </tr>
          <tr>
            <th scope="row" :colspan="named ? 3 : 2"><b>{{ $t('usage.total') }}</b></th>
            <td v-for="key in NUMBERS" :key="key" class="most">{{ format(total(key)) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="total('unknown')" class="note">{{ $t('usage.unknown', { count: total('unknown') }) }}</p>
    <p class="note">{{ $t('usage.text') }}</p>
  </template>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getTokenUsage } from '../api/simulation'

const props = defineProps({
  simulationIds: { type: Array, required: true },
  // 每次模拟的名称；比较多个版本时显示
  names: Array
})

const NUMBERS = ['calls', 'input', 'output']

const { locale } = useI18n()
const rows = ref(null)
const error = ref('')
const named = Boolean(props.names)

const format = (value) => (value ?? 0).toLocaleString(locale.value)
// 阅读文档的部分由所有版本共用，只计算一次
const total = (key) => rows.value.reduce((sum, row) => sum + (row[key] || 0), 0)

onMounted(async () => {
  try {
    const answers = await Promise.all(props.simulationIds.map(getTokenUsage))
    rows.value = answers.flatMap(({ data }, index) => data.steps
      .filter(row => index === 0 || row.step !== 'document')
      .map(row => ({ ...row, version: props.names?.[index] || '' })))
  } catch (err) {
    error.value = err.message
  }
})
</script>

<style scoped>
td {
  width: auto;
  padding-left: 16px;
}

.note {
  margin-top: 12px;
}
</style>
