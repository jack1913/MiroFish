<template>
  <li v-for="item in availableLocales" :key="item.key" :lang="item.key">
    <button type="button" class="link" :aria-current="item.key === locale ? 'true' : undefined" @click="choose(item.key)">
      {{ item.label }}
    </button>
  </li>
</template>

<script setup>
import { useI18n } from 'vue-i18n'
import { availableLocales } from '../i18n'

const { locale } = useI18n()

const choose = (key) => {
  locale.value = key
  localStorage.setItem('locale', key)
}
</script>
