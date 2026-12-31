<template>
  <section>
    <!-- 同一个问题，讨论前后各问一次 -->
    <details :open="plan.question !== ''">
      <summary>{{ $t('plan.pollTitle') }}</summary>
      <p class="wf-muted">{{ $t('plan.pollText') }}</p>
      <label class="field">
        <span>{{ $t('plan.question') }}</span>
        <textarea v-model="plan.question" rows="2" :placeholder="$t('plan.questionExample')"></textarea>
      </label>
      <label class="field">
        <span>{{ $t('plan.options') }}</span>
        <textarea v-model="plan.options" rows="4" :placeholder="$t('plan.optionsExample')"></textarea>
      </label>
    </details>

    <!-- 讨论中途发生的事件 -->
    <details :open="plan.events.length > 0">
      <summary>{{ $t('plan.eventsTitle') }}</summary>
      <p class="wf-muted">{{ $t('plan.eventsText') }}</p>
      <div v-for="(event, index) in plan.events" :key="index" class="event">
        <label class="field round">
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
        <button type="button" class="wf-link" @click="plan.events.splice(index, 1)">{{ $t('plan.removeEvent') }}</button>
      </div>
      <button type="button" class="wf-link" @click="addEvent">{{ $t('plan.addEvent') }}</button>
    </details>

    <!-- 费用 -->
    <details :open="!plan.addToGraph || Boolean(plan.tokenLimit)">
      <summary>{{ $t('plan.costTitle') }}</summary>
      <label class="check">
        <input v-model="plan.addToGraph" type="checkbox" />
        <span>
          {{ $t('plan.addToGraph') }}
          <span class="wf-muted">{{ $t('plan.addToGraphText') }}</span>
        </span>
      </label>
      <label class="field">
        <span>{{ $t('plan.tokenLimit') }}</span>
        <input v-model.number="plan.tokenLimit" type="number" min="1" step="1000" :placeholder="$t('plan.tokenLimitNone')" />
      </label>
      <p class="wf-muted">{{ $t('plan.tokenLimitText') }}</p>
    </details>
  </section>
</template>

<script setup>
const plan = defineModel({ type: Object, required: true })

const props = defineProps({
  people: { type: Array, required: true },
  rounds: { type: Number, required: true }
})

const addEvent = () => plan.value.events.push({
  round: Math.max(1, Math.round(props.rounds / 2)),
  poster_agent_id: props.people[0].id,
  content: ''
})
</script>

<style scoped>
.check {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;
}

.check input {
  flex-shrink: 0;
  width: 18px;
  height: 18px;
  margin-top: 3px;
  accent-color: #000;
}

.check .wf-muted {
  display: block;
}

.event {
  display: grid;
  grid-template-columns: 90px minmax(0, 1fr);
  gap: 0 16px;
  margin-bottom: 18px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.event .text {
  grid-column: 1 / -1;
}

.event .wf-link {
  grid-column: 1 / -1;
  justify-self: start;
}
</style>
