<template>
  <!-- 每句话是一条完整的翻译，可修改的部分是链接 -->
  <p class="sentence">
    <i18n-t :keypath="past ? 'run.peoplePast' : 'run.people'" :plural="count" tag="span" scope="global">
      <template #people><b>{{ $t('run.count', { n: count }, count) }}</b></template>
    </i18n-t>
    <template v-for="(item, index) in sentences" :key="index">
      {{ ' ' }}<i18n-t :keypath="item.key" tag="span" scope="global">
        <template #link>
          <b v-if="past">{{ item.link }}</b>
          <router-link v-else class="edit" :to="{ query: { view: 'settings' }, hash: item.hash }">{{ item.link }}</router-link>
        </template>
        <template v-for="(value, name) in item.values" #[name] :key="name">{{ value }}</template>
      </i18n-t>
    </template>
  </p>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const { t, locale } = useI18n()

const props = defineProps({
  count: { type: Number, required: true },
  plan: { type: Object, required: true },
  length: Object, // { key, rounds, minutes }
  names: { type: Function, required: true }, // 账号编号 -> 名称
  past: Boolean
})

const sentences = computed(() => {
  const { question, events, tokenLimit, addToGraph } = props.plan
  const found = []
  if (props.length && !props.past) {
    const { key, rounds, minutes } = props.length
    found.push({
      key: 'run.length', hash: '#length', link: t(`step2.${key}`),
      values: { rounds: t('run.rounds', { n: rounds }, rounds), minutes: t('run.minutes', { n: minutes }, minutes) }
    })
  }
  const asked = question.trim() !== ''
  if (asked || !props.past) {
    found.push({ key: asked ? 'run.question' : 'run.noQuestion', hash: '#question', link: t(asked ? 'run.questionLink' : 'run.noQuestionLink') })
  }
  if (events.length === 1) {
    found.push({
      key: 'run.event', hash: '#events', link: t('run.eventLink', { round: events[0].round }),
      values: { name: props.names(events[0].poster_agent_id) }
    })
  } else if (events.length > 1) {
    found.push({ key: 'run.events', hash: '#events', link: t('run.eventsLink', { n: events.length }) })
  }
  if (tokenLimit) found.push({ key: 'run.limit', hash: '#cost', link: t('run.limitLink', { n: tokenLimit.toLocaleString(locale.value) }) })
  if (addToGraph) found.push({ key: 'run.graph', hash: '#cost', link: t('run.graphLink') })
  return found
})
</script>
