<template>
  <svg class="fish" :class="stance || 'neutral'" viewBox="0 0 48 25" aria-hidden="true" v-html="fishShape(stance)"></svg>
</template>

<script setup>
import { fishShape } from '../utils/fish'

// 只用颜色和形状表示态度时，旁边必须有名字或文字
defineProps({ stance: String })
</script>

<style>
.fish {
  display: inline-block;
  flex: none;
  width: 38px;
  height: 20px;
  color: var(--slate);
  vertical-align: -3px;
}

.fish.supportive {
  color: var(--fish);
}

.fish.opposing {
  color: var(--against);
  transform: scaleX(-1);
}

@media (max-width: 900px) {
  .fish {
    width: 32px;
    height: 17px;
  }
}
</style>
