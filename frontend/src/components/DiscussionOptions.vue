<template>
  <div class="settings">
    <!-- 同一个问题，讨论前后各问一次 -->
    <section id="question">
      <h2>{{ $t('plan.pollTitle') }}</h2>
      <p class="note">{{ $t('plan.pollText') }}</p>
      <label class="field">
        <span>{{ $t('plan.question') }}</span>
        <textarea v-model="plan.question" rows="2" :placeholder="$t('plan.questionExample')"></textarea>
      </label>
      <label class="field">
        <span>{{ $t('plan.options') }}</span>
        <textarea v-model="plan.options" rows="4" :placeholder="$t('plan.optionsExample')"></textarea>
      </label>
    </section>

    <section id="length">
      <h2>{{ $t('step2.lengthTitle') }}</h2>
      <div class="lengths">
        <label v-for="option in lengths" :key="option.key" class="pick">
          <input v-model="rounds" type="radio" name="rounds" :value="option.rounds" />
          <span><b>{{ $t(`step2.${option.key}`) }}</b>{{ $t('run.rounds', { n: option.rounds }, option.rounds) }}, {{ $t('step2.lengthMinutes', { n: option.minutes }) }}</span>
        </label>
      </div>
      <p class="note">{{ $t('step2.lengthText') }}</p>
    </section>

    <!-- 讨论中途发生的事件 -->
    <section id="events">
      <h2>{{ $t('plan.eventsTitle') }}</h2>
      <p class="note">{{ $t('plan.eventsText') }}</p>
      <div v-for="(event, index) in plan.events" :key="index" class="event">
        <label class="field">
          <span>{{ $t('plan.round') }}</span>
          <input v-model.number="event.round" type="number" min="1" :max="rounds" />
        </label>
        <label class="field">
          <span>{{ $t('plan.poster') }}</span>
          <select v-model="event.poster_agent_id">
            <option v-for="person in people" :key="person.id" :value="person.id">{{ person.name }}</option>
          </select>
        </label>
        <label class="field text">
          <span>{{ $t('plan.eventContent') }}</span>
          <textarea v-model="event.content" rows="2" :placeholder="$t('plan.eventExample')"></textarea>
        </label>
        <button type="button" class="link" @click="plan.events.splice(index, 1)">{{ $t('plan.removeEvent') }}</button>
      </div>
      <p class="add"><button type="button" class="link" @click="addEvent">{{ $t(plan.events.length ? 'plan.addAnotherEvent' : 'plan.addEvent') }}</button></p>
    </section>

    <section id="cost">
      <h2>{{ $t('plan.costTitle') }}</h2>
      <label class="field">
        <span>{{ $t('plan.tokenLimit') }}</span>
        <input v-model.number="plan.tokenLimit" type="number" min="1" step="1000" :placeholder="$t('plan.tokenLimitNone')" />
      </label>
      <p class="note">{{ $t('plan.tokenLimitText') }}</p>
      <label class="pick">
        <input v-model="plan.addToGraph" type="checkbox" />
        <span><b>{{ $t('plan.addToGraph') }}</b>{{ $t('plan.addToGraphText') }}</span>
      </label>
    </section>
  </div>
</template>

<script setup>
const plan = defineModel({ type: Object, required: true })
const rounds = defineModel('rounds', { type: Number, required: true })

const props = defineProps({
  people: { type: Array, required: true },
  lengths: { type: Array, required: true } // [{ key, rounds, minutes }]
})

const addEvent = () => plan.value.events.push({
  round: Math.max(1, Math.round(rounds.value / 2)),
  poster_agent_id: props.people[0].id,
  content: ''
})
</script>

<style scoped>
.settings {
  max-width: 720px;
}

section {
  scroll-margin-top: 24px;
}

section + section {
  margin-top: var(--s6);
}

h2 + .note,
.field + .note,
.lengths + .note {
  margin-top: var(--s2);
}

.lengths {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 4px var(--s3);
  margin-top: var(--s3);
}

.event {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr);
  gap: 0 var(--s3);
}

.event + .event {
  margin-top: var(--s4);
  border-top: 1px solid var(--line);
}

.event .text,
.event .link {
  grid-column: 1 / -1;
}

.event .link {
  justify-self: start;
  margin-top: 12px;
}

.add,
.note + .pick {
  margin-top: var(--s3);
}
</style>
