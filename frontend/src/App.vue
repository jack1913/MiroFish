<template>
  <!-- 换到另一次模拟或报告时重新创建页面；构建图谱时项目 ID 会改变，页面必须保留 -->
  <router-view :key="[$route.name, $route.params.simulationId, $route.params.reportId].join()" />
</template>

<script setup>
import { watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'

const { t, locale } = useI18n()

watchEffect(() => {
  document.documentElement.lang = locale.value
  document.title = t('meta.title')
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}
</style>
