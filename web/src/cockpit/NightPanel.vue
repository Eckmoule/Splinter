<script setup>
import { computed } from 'vue'
import { dayShort, duration, hour, num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import Hypnogram from '../ui/Hypnogram.vue'
const props = defineProps({ night: Object })
const stages = computed(() => [
  { k: 'Profond', v: props.night.deep_s, n: props.night.normal.deep_s, c: '#8a5cff' }, { k: 'Léger', v: props.night.light_s, c: '#6f9dff' },
  { k: 'Paradoxal', v: props.night.rem_s, n: props.night.normal.rem_s, c: '#ff6aa2' }, { k: 'Éveil', v: props.night.awake_s, c: '#ffd56a' },
])
const diff = computed(() => Math.round((props.night.sleep_s - props.night.normal.sleep_s) / 60))
</script>

<template>
  <HudPanel title="Dernière nuit" :subtitle="`${dayShort(night.date)} · ${hour(night.bed_min)} → ${hour(night.wake_min)}`" domain="recup" :delay="90">
    <template #actions><span class="score num" :title="`Score de sommeil Garmin ; ta moyenne : ${num(night.normal.sleep_score)}`">{{ num(night.sleep_score) }}<small>/100</small></span></template>
    <div class="big"><strong>{{ duration(night.sleep_s) }}</strong><span class="small" :class="diff >= 0 ? 'up' : 'down'">{{ diff >= 0 ? '+' : '−' }}{{ Math.abs(diff) }} min vs ta moyenne</span></div>
    <Hypnogram v-if="night.detail" :night="night.detail" :height="120" />
    <ul><li v-for="s in stages" :key="s.k"><i :style="{ background: s.c, boxShadow: `0 0 8px ${s.c}` }" /><span class="faint">{{ s.k }}</span><b class="num">{{ duration(s.v) }}</b></li></ul>
  </HudPanel>
</template>

<style scoped>
.big { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; } strong { font-size: 34px; font-weight: 500; line-height: 1; }
.score { font-size: 24px; color: var(--violet); text-shadow: 0 0 18px var(--violet); } small { font-size: 12px; color: var(--ink-3); }
ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px 16px; font-size: 13.5px; white-space: nowrap; }
li { display: flex; align-items: center; gap: 7px; min-width: 0; } li b { margin-left: auto; font-weight: 500; } i { width: 8px; height: 8px; flex: none; border-radius: 3px; }
</style>
