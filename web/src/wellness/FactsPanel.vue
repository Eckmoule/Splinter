<script setup>
// Les records de ton corps depuis le premier jour.
import { day, duration, num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
defineProps({ facts: Array })
const ICON = { night: 'lune', score: 'star', hrv: 'zap', rhr: 'coeur', calm: 'motion', active: 'feu' }
</script>

<template>
  <HudPanel title="Records de ton corps" subtitle="Depuis le premier jour" :delay="80">
    <ul>
      <li v-for="f in facts" :key="f.key"><Icon :name="ICON[f.key]" :size="20" /><span><span class="small muted">{{ f.label }}</span><b class="num">{{ f.unit === 's' ? duration(f.value) : num(f.value) }}<small v-if="f.unit !== 's'">{{ f.unit }}</small></b></span><span class="small faint num">{{ day(f.date) }}</span></li>
    </ul>
  </HudPanel>
</template>

<style scoped>
ul { list-style: none; margin: 0; padding: 0; flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: 8px; }
li { display: grid; grid-template-columns: 26px 1fr auto; align-items: center; gap: 12px; } svg { color: var(--accent); filter: drop-shadow(0 0 8px var(--accent)); }
li > span:nth-child(2) { display: flex; flex-direction: column; line-height: 1.3; } b { font-weight: 500; font-size: 20px; } small { font-size: 13px; color: var(--ink-2); margin-left: 5px; font-weight: 400; }
</style>
