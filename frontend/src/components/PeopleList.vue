<template>
  <div>
    <template v-if="groups.length">
      <div class="shoal" role="group" :aria-label="$t('step2.stancesTitle')">
        <button v-for="group in groups" :key="group.stance" type="button" :aria-pressed="filter === group.stance"
          @click="chosenStance = filter === group.stance ? null : group.stance">
          <span class="fishes">
            <FishMark v-for="n in Math.min(group.count, MOST_FISH)" :key="n" :stance="group.stance" />
          </span>
          <span class="label">{{ $t(`step2.stance_${group.stance}`) }} {{ group.count }}</span>
        </button>
      </div>
      <p class="note">{{ $t('step2.filterText') }}</p>
    </template>

    <slot />

    <ul class="people">
      <li v-for="person in shown" :key="person.id">
        <button type="button" @click="$emit('open', person.id)">
          <FishMark v-if="person.stance" :stance="person.stance" />
          <span class="who"><b>{{ person.name }}</b><span class="note">{{ person.profession }}</span></span>
          <span class="bio">{{ person.bio }}</span>
          <span v-if="person.stance" class="stance" :class="{ against: person.stance === 'opposing' }">{{ $t(`step2.stance_${person.stance}`) }}</span>
        </button>
      </li>
    </ul>
    <p v-if="matching.length > shown.length" class="more">
      <button type="button" class="link" @click="all = true">{{ $t('step2.showAll', { count: matching.length }) }}</button>
    </p>
    <p v-if="leftOut.length" class="more">
      {{ $t('plan.leftOut') }}
      <template v-for="(person, index) in leftOut" :key="person.id">
        <template v-if="index">, </template><span>{{ person.name }}</span><template v-if="editable">
          {{ ' ' }}<button type="button" class="link" @click="$emit('toggle', person.id)">{{ $t('plan.restore') }}</button></template>
      </template>
    </p>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { STANCES } from '../utils/groups'
import FishMark from './FishMark.vue'

const FIRST_VISIBLE = 12
const MOST_FISH = 12

const props = defineProps({
  people: { type: Array, required: true }, // [{ id, name, profession, bio, stance, excluded }]
  editable: Boolean
})

defineEmits(['open', 'toggle'])

const chosenStance = ref(null)
const all = ref(false)

const taking = computed(() => props.people.filter(person => !person.excluded))
const leftOut = computed(() => props.people.filter(person => person.excluded))
const groups = computed(() => STANCES
  .map(stance => ({ stance, count: taking.value.filter(person => person.stance === stance).length }))
  .filter(group => group.count > 0))
// 该态度的最后一个人离开后，筛选不再有效
const filter = computed(() => groups.value.some(group => group.stance === chosenStance.value) ? chosenStance.value : null)
const matching = computed(() => taking.value
  .filter(person => !filter.value || person.stance === filter.value)
  .sort((a, b) => STANCES.indexOf(a.stance) - STANCES.indexOf(b.stance)))
const shown = computed(() => all.value ? matching.value : matching.value.slice(0, FIRST_VISIBLE))
</script>

<style scoped>
.shoal {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 32px;
  margin-bottom: 8px;
}

.shoal button {
  max-width: 330px;
  padding: 4px 0 8px;
  border: 0;
  border-bottom: 3px solid transparent;
  background: none;
  text-align: left;
}

.shoal button:hover {
  border-color: var(--line);
}

.shoal button[aria-pressed='true'] {
  border-color: var(--ink);
  font-weight: 700;
}

.label {
  display: block;
}

.label::first-letter {
  text-transform: uppercase;
}

.fishes {
  display: flex;
  flex-wrap: wrap;
  gap: 5px 7px;
  margin-bottom: 8px;
}

.fishes .fish {
  width: 46px;
  height: 24px;
}

.people {
  margin-top: 28px;
  border-top: 1px solid var(--line);
}

.people li {
  border-bottom: 1px solid var(--line);
}

.people button {
  display: grid;
  grid-template-columns: 38px 230px minmax(0, 1fr) 100px;
  gap: 0 20px;
  align-items: baseline;
  width: 100%;
  padding: 16px 0;
  border: 0;
  background: none;
  text-align: left;
  overflow-wrap: anywhere;
}

.people b {
  display: block;
  color: var(--ink);
  font-size: 22px;
  line-height: 1.2;
}

.people button:hover b {
  text-decoration: underline;
  text-underline-offset: 4px;
}

.who .note {
  display: block;
  margin-top: 2px;
  line-height: 1.3;
}

.stance {
  text-align: right;
}

.more {
  margin-top: var(--s4);
}

@media (max-width: 900px) {
  .fishes .fish {
    width: 32px;
    height: 17px;
  }

  .people button {
    grid-template-columns: 32px minmax(0, 1fr) auto;
    gap: 0 12px;
  }

  .people .bio {
    grid-row: 2;
    grid-column: 2 / 4;
    padding-top: 4px;
  }
}
</style>
