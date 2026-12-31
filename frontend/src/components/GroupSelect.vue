<template>
  <label v-if="groups.length > 1" class="group">
    {{ $t('groups.label') }}
    <select v-model="group">
      <option value="">{{ $t('groups.everyone') }}</option>
      <optgroup v-for="kind in ['stance', 'type']" :key="kind" :label="$t(`groups.${kind}`)">
        <option v-for="item in groups.filter(item => item[kind])" :key="item.key" :value="item.key">
          {{ item.stance ? $t(`step2.stance_${item.stance}`) : typeLabel(item.type) }} ({{ item.count }})
        </option>
      </optgroup>
    </select>
  </label>
</template>

<script setup>
import { computed } from 'vue'
import { groupsOf, typeLabel } from '../utils/groups'

const group = defineModel({ type: String, required: true })
const props = defineProps({ people: { type: Array, required: true } })
const groups = computed(() => groupsOf(props.people))
</script>

<style scoped>
.group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 14px 0;
}

select {
  max-width: 100%;
  padding: 8px 12px;
  border: 2px solid #8C8C8C;
  border-radius: 0;
  background: #FFF;
  color: inherit;
  font: inherit;
}
</style>
