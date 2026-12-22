<script setup>
// Avant, il y a un an, maintenant : dix mesures de progression.
import { fixed, num, signed } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'

defineProps({ items: Array })
const show = (m, v) => (v == null ? '–' : m.digits === 2 ? fixed(v, 2) : num(v, m.digits))
/** Écart parlant : en pourcentage, sauf s'il devient démesuré. */
const gap = (m) => (Math.abs(m.change_pct) >= 200 ? `× ${num(m.now / m.start, 1)}` : `${signed(m.change_pct)} %`)
</script>

<template>
  <div class="grid">
    <HudPanel v-for="(m, i) in items" :key="m.key" class="tile" :delay="(i % 5) * 60">
      <span class="small muted">{{ m.label }}</span>
      <strong><CountUp :value="m.now" :from="m.start" :format="(v) => show(m, v)" :ms="1800" /><small>{{ m.unit }}</small></strong>
      <span class="gain num" :class="m.improved ? 'up' : 'watch'">{{ m.improved ? '▲' : '▼' }} {{ gap(m) }}</span>
      <span class="path small faint num"><span>{{ show(m, m.start) }}<em>au début</em></span><i /><span>{{ show(m, m.year) }}<em>il y a 1 an</em></span><i class="last" /><span class="now">{{ show(m, m.now) }}<em>maintenant</em></span></span>
    </HudPanel>
  </div>
</template>

<style scoped>
.grid { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }
.tile { padding: 15px 17px; gap: 4px; }
strong { font-size: 34px; font-weight: 500; line-height: 1.1; white-space: nowrap; }
strong small { font-size: 14px; color: var(--ink-3); margin-left: 6px; font-weight: 400; }
.gain { position: absolute; right: 17px; top: 15px; font-weight: 600; font-size: 14px; }
.path { display: flex; align-items: flex-start; gap: 7px; margin-top: 6px; }
.path span { display: flex; flex-direction: column; line-height: 1.25; white-space: nowrap; }
.path em { font-style: normal; font-size: 11px; }
.path i { flex: 1; height: 2px; margin-top: 8px; border-radius: 2px; background: rgba(126, 203, 255, 0.22); }
.path i.last { background: linear-gradient(90deg, rgba(126, 203, 255, 0.22), var(--accent)); box-shadow: 0 0 10px -2px var(--accent); }
.path .now { color: var(--accent); }
@media (max-width: 1280px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 860px) { .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; } .tile { padding: 12px; } strong { font-size: 25px; } .gain { position: static; } .path em { display: none; } }
</style>
