<script setup>
// Tes nuits, mois par mois : durée moyenne et répartition entre les phases.
import { computed } from 'vue'
import { C, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { MONTHS, addDays, duration, month, num } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ health: Object })
const MIN_NIGHTS = 8
const PHASES = [['deep_s', 'Profond', '#8a5cff'], ['light_s', 'Léger', '#6f9dff'], ['rem_s', 'Paradoxal', '#ff6aa2']]
const mean = (list) => (list.length ? list.reduce((a, b) => a + b, 0) / list.length : null)
const months = computed(() => {
  const s = props.health.series
  const acc = new Map()
  s.sleep_s.forEach((v, i) => { if (v != null) { const k = addDays(props.health.start, i).slice(0, 7); acc.set(k, [...(acc.get(k) ?? []), i]) } })
  return [...acc].filter(([, l]) => l.length >= MIN_NIGHTS).map(([k, l]) => ({ k, nights: l.length, sleep: mean(l.map((i) => s.sleep_s[i])), score: mean(l.map((i) => s.sleep_score[i]).filter((v) => v != null)), parts: PHASES.map(([key]) => mean(l.map((i) => s[key][i] ?? 0))) }))
})
/** Même période, l'an dernier : 90 dernières nuits contre les 90 mêmes jours un an plus tôt. */
const versus = computed(() => {
  const v = props.health.series.sleep_s
  const cut = (from, to) => mean(v.slice(Math.max(0, from), Math.max(0, to)).filter((x) => x != null))
  return { now: cut(v.length - 90, v.length), then: v.length > 455 ? cut(v.length - 455, v.length - 365) : null }
})
const option = computed(() => ({
  ...base(),
  tooltip: tooltip((items) => { const d = months.value[items[0].dataIndex]; return bubble(`${month(d.k)} · ${num(d.nights)} nuits`, PHASES.map(([, n, c], i) => row(c, n, duration(d.parts[i]))).reverse().join('') + row('#fff', 'Par nuit', duration(d.sleep)) + row(C.ink3, 'Score moyen', num(d.score))) }, { axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(126,220,255,.06)' } } }),
  xAxis: { type: 'category', data: months.value.map((d) => d.k), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } }, axisLabel: { color: C.ink3, hideOverlap: true, formatter: (v) => { const [y, m] = v.split('-'); return m === '01' ? `{y|${y}}` : MONTHS[m - 1] }, rich: { y: { color: C.ink, fontWeight: 600, fontSize: 13 } } } },
  yAxis: yAxis((v) => `${num(v / 3600)} h`, { interval: 7200 }),
  series: PHASES.map(([, name, color], i) => ({ name, type: 'bar', stack: 'nuit', barWidth: '62%', data: months.value.map((d) => d.parts[i]), itemStyle: { color, borderColor: '#0a1422', borderWidth: 1.5, borderRadius: i === 2 ? [5, 5, 0, 0] : 0 } })),
}))
</script>

<template>
  <HudPanel title="Tes nuits, mois par mois" subtitle="Durée moyenne par nuit et répartition des phases">
    <template #actions><span v-for="[, n, c] in PHASES" :key="n" class="key small"><i :style="{ background: c }" />{{ n }}</span></template>
    <Chart :option="option" :height="270" fill label="Sommeil moyen par mois" />
    <p class="small muted">Ces 90 dernières nuits : <b>{{ duration(versus.now) }}</b> en moyenne<template v-if="versus.then">, contre {{ duration(versus.then) }} à la même période l'an dernier</template>.</p>
  </HudPanel>
</template>

<style scoped>.key { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-2); margin-left: 6px; } i { width: 9px; height: 9px; border-radius: 3px; } b { color: var(--ink); font-weight: 600; }</style>
