<template>
  <div>
    <h2>{{ $t('step2.openingPosts') }}</h2>
    <p v-if="!listed.length" class="gap">{{ $t('plan.noFirstPosts') }}</p>
    <article v-for="(post, index) in listed" :key="index" class="say">
      <FishMark :stance="post.person?.stance" />
      <div>
        <h3>{{ post.person?.name }} <span v-if="post.person?.stance">{{ $t(`step2.stance_${post.person.stance}`) }}</span></h3>
        <p>{{ post.content }}</p>
      </div>
    </article>
    <p v-if="listed.length < posts.length" class="note gap">{{ $t('step2.postsLeftOut', { n: posts.length - listed.length }) }}</p>

    <div v-if="direction" class="block">
      <h2>{{ $t('step2.openingTitle') }}</h2>
      <p class="direction">{{ direction }}</p>
      <p class="note gap">{{ $t('step2.openingText') }}</p>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import FishMark from './FishMark.vue'

const props = defineProps({
  posts: { type: Array, required: true }, // [{ content, person }]
  direction: String
})

// 不参加讨论的人不会发表开场帖子
const listed = computed(() => props.posts.filter(post => !post.person?.excluded))
</script>

<style scoped>
.gap {
  margin-top: var(--s4);
}

.direction {
  max-width: 66ch;
}
</style>
