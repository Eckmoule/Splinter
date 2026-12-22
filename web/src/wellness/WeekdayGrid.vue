<script setup>
// Ta semaine type : moyenne de chaque jour sur un an, colorée selon l'écart à ta moyenne.
import { computed } from 'vue'
import { duration, hour, num, toDate } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ health: Object })
const SPAN = 365
const DAYS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
const ROWS = [
  { key: 'sleep_s', label: 'Sommeil', show: duration, better: 1 }, { key: 'bed_min', label: 'Coucher', show: hour, better: -1 }, { key: 'hrv_night', label: 'HRV', unit: 'ms', better: 1 },
  { key: 'bb_wake', label: 'Énergie', unit: '%', better: 1 }, { key: 'stress_avg', label: 'Stress', better: -1 }, { key: 'steps', label: 'Pas', better: 1, last: true },
]
const start = computed(() => (toDate(props.health.start).getDay() + 6) % 7)
const table = computed(() => ROWS.map((r) => {
  const v = props.health.series[r.key]
  const sums = Array.from({ length: 7 }, () => [0, 0])
  for (let i = Math.max(0, v.length - SPAN); i < v.length - (r.last ? 1 : 0); i++) if (v[i] != null) { const d = (i + start.value) % 7; sums[d][0] += v[i]; sums[d][1]++ }
  const means = sums.map(([a, n]) => (n ? a / n : null))
  const all = means.reduce((a, b) => a + b, 0) / 7
  const widest = Math.max(...means.map((m) => Math.abs(m - all))) || 1
  return { ...r, cells: means.map((m) => ({ text: `${(r.show ?? num)(m)}`, t: ((m - all) / widest) * r.better })), means }
}))
const tint = (t) => ({ background: `color-mix(in srgb, ${t >= 0 ? '#35f0b8' : '#ff8a4a'} ${Math.round(Math.abs(t) ** 1.2 * 46)}%, rgba(126, 203, 255, 0.05))` })
const sleep = computed(() => { const m = table.value[0].means; const [a, b] = [m.indexOf(Math.max(...m)), m.indexOf(Math.min(...m))]; return { best: DAYS[a], long: m[a], worst: DAYS[b], short: m[b] } })
</script>

<template>
  <HudPanel title="Ta semaine type" subtitle="Moyennes sur un an ; la nuit compte pour le jour du réveil" :delay="80">
    <template #actions><span class="key small"><i class="good" />mieux que ta moyenne</span><span class="key small"><i class="bad" />moins bien</span></template>
    <div class="scroll">
      <table class="num">
        <thead><tr><td /><th v-for="d in DAYS" :key="d" scope="col"><abbr :title="d">{{ d.slice(0, 3) }}</abbr></th></tr></thead>
        <tbody><tr v-for="r in table" :key="r.key"><th scope="row">{{ r.label }}<small v-if="r.unit">{{ r.unit }}</small></th><td v-for="(c, i) in r.cells" :key="i" :style="tint(c.t)">{{ c.text }}</td></tr></tbody>
      </table>
    </div>
    <p class="small muted">Ta nuit la plus longue se termine le <b>{{ sleep.best }}</b> ({{ duration(sleep.long) }}), la plus courte le <b>{{ sleep.worst }}</b> ({{ duration(sleep.short) }}).</p>
  </HudPanel>
</template>

<style scoped>
.scroll { container-type: inline-size; overflow-x: auto; flex: 1; display: flex; } table { width: 100%; min-width: 440px; border-collapse: separate; border-spacing: 4px; margin: 0 -4px; height: 100%; }
th { font-weight: 400; color: var(--ink-2); font-size: 13px; text-align: center; } tbody th { text-align: left; white-space: nowrap; padding-right: 8px; color: var(--ink); font-size: 14px; } abbr { text-decoration: none; } small { color: var(--ink-3); margin-left: 5px; }
tbody td { text-align: center; border-radius: 8px; padding: 9px 4px; font-size: 14.5px; white-space: nowrap; }
@container (max-width: 480px) { table { min-width: 368px; border-spacing: 3px; } tbody th { font-size: 13px; padding-right: 4px; } tbody td { font-size: 13px; padding: 9px 2px; } }
.key { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-2); margin-left: 6px; white-space: nowrap; } i { width: 9px; height: 9px; border-radius: 3px; } .good { background: #35f0b8; } .bad { background: #ff8a4a; } b { color: var(--ink); font-weight: 600; }
</style>
