<template>
  <label v-if="groups.length > 1" class="group">
    <span>{{ label || $t('groups.label') }}</span>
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
const props = defineProps({
  people: { type: Array, required: true },
  label: String
})
const groups = computed(() => groupsOf(props.people))
</script>

<style>
.group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 14px;
  margin-top: var(--s4);
}

.group select {
  width: auto;
  max-width: 100%;
}
</style>
