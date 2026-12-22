<script setup>
// Année contre année : cumul jour après jour, et bilan de chaque millésime.
import { computed, ref } from 'vue'
import { C, base, bubble, glow, row, tooltip, yAxis } from '../lib/charts'
import { MONTHS, dayShort, daysBetween, num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ years: Array, today: String })
const metric = ref('km')
const METRICS = [{ id: 'km', label: 'Distance' }, { id: 'd_plus', label: 'Dénivelé' }]
const unit = computed(() => (metric.value === 'km' ? 'km' : 'm D+'))
const TINTS = [C.cyan, C.violet, C.orange, C.mint, C.rose] // de l'année en cours à la plus ancienne
const now = computed(() => props.years.at(-1))
const before = computed(() => props.years.at(-2))
const index = computed(() => daysBetween(`${props.today.slice(0, 4)}-01-01`, props.today))
const cum = (y) => y[`cum_${metric.value}`]
const pace = computed(() => {
  if (!before.value) return null
  const [a, b] = [cum(now.value)[index.value] ?? cum(now.value).at(-1), cum(before.value)[index.value] ?? cum(before.value).at(-1)]
  return b ? { gap: a - b, pct: Math.round((100 * (a - b)) / b) } : null
})
const dateOf = (i) => { const d = new Date(2024, 0, 1 + i, 12); return dayShort(`2024-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`) }
const FIRST = [0, 31, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
const option = computed(() => ({
  ...base({ grid: { left: 0, right: 54, top: 16, bottom: 0, containLabel: true } }),
  tooltip: tooltip((items) => {
    const shown = items.filter((i) => !i.seriesName.startsWith('_') && i.value[1] != null)
    return shown.length ? bubble(dateOf(shown[0].value[0]), shown.map((i) => row(i.color?.colorStops?.[0]?.color ?? i.color, i.seriesName, `${num(i.value[1])} ${unit.value}`)).reverse().join('')) : ''
  }),
  xAxis: {
    type: 'value', min: 0, max: 365, axisTick: { show: false }, splitLine: { show: false }, axisLine: { lineStyle: { color: C.axis } },
    axisLabel: { color: C.ink3, customValues: FIRST.filter((_, m) => m % 2 === 0).map((d) => d + 14), formatter: (v) => MONTHS[FIRST.findLastIndex((d) => d <= v)] },
  },
  yAxis: yAxis((v) => num(v), { splitNumber: 4 }),
  series: props.years.flatMap((y, i) => {
    const age = props.years.length - 1 - i
    const points = cum(y).map((v, d) => [d, v]).slice(0, y === now.value ? index.value + 1 : undefined)
    return glow(String(y.year), points, TINTS[age % TINTS.length], { width: age ? 2 : 3.6, area: age ? 0 : 0.2, smooth: 0, pulse: !age, z: 10 - age,
      endLabel: { show: !!age, formatter: String(y.year), color: TINTS[age % TINTS.length], fontSize: 13 } })
  }),
}))
</script>

<template>
  <HudPanel title="Année contre année">
    <template #actions><Segmented v-model="metric" :options="METRICS" label="Mesure" /></template>
    <p v-if="pace" class="lead"><b class="num">{{ num(cum(now).at(-1)) }} {{ unit }}</b> en {{ now.year }} : <span class="num" :class="pace.gap >= 0 ? 'up' : 'watch'">{{ signed(pace.pct) }} %</span> par rapport à {{ before.year }} à la même date.</p>
    <Chart :option="option" :height="290" fill :label="`Cumul de ${unit} par année`" />
    <table>
      <thead><tr><th>Année</th><th>Sorties</th><th>Distance</th><th>D+</th><th>Heures</th><th>Plus longue</th></tr></thead>
      <tbody><tr v-for="y in [...years].reverse()" :key="y.year"><td><b>{{ y.year }}</b><small v-if="!y.complete" class="faint">{{ y === now ? 'en cours' : 'partielle' }}</small></td><td class="num">{{ y.runs }}</td><td class="num">{{ num(y.km) }} km</td><td class="num">{{ num(y.d_plus) }} m</td><td class="num">{{ num(y.hours) }}</td><td class="num">{{ num(y.longest, 1) }} km</td></tr></tbody>
    </table>
  </HudPanel>
</template>

<style scoped>
.lead { font-size: 17px; color: var(--ink-2); } .lead b { color: var(--ink); font-weight: 500; font-size: 20px; } .lead span { font-weight: 600; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { font-weight: 400; color: var(--ink-3); font-size: 12.5px; } th, td { text-align: right; padding: 6px 0 6px 8px; } td { border-top: 1px solid var(--line); }
th:first-child, td:first-child { text-align: left; padding-left: 0; } b { font-weight: 500; } td small { margin-left: 6px; }
@media (max-width: 560px) { th:nth-child(5), td:nth-child(5), th:nth-child(2), td:nth-child(2) { display: none; } }
</style>
