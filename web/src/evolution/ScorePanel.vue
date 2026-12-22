<script setup>
// Scores d'endurance et de côte, avec les niveaux à franchir.
import { computed, ref } from 'vue'
import { C, alpha, base, dateTip, glow, timeAxis, yAxis } from '../lib/charts'
import { daysBetween, num } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ endurance: Array, levels: Object, hill: Array })
const NAMES = { intermediate: 'Intermédiaire', trained: 'Entraîné', welltrained: 'Bien entraîné', expert: 'Expert', superior: 'Supérieur', elite: 'Élite' }
const kind = ref('endurance')
const KINDS = [{ id: 'endurance', label: 'Endurance' }, { id: 'hill', label: 'Côte' }]
const points = computed(() => props[kind.value])
const steps = computed(() => Object.entries(props.levels ?? {}).filter(([, v]) => v).sort((a, b) => a[1] - b[1]))
const now = computed(() => points.value.at(-1)?.[1])
const next = computed(() => (kind.value === 'endurance' ? steps.value.find(([, v]) => v > now.value) : null))
const option = computed(() => {
  const values = points.value.map((p) => p[1])
  const top = next.value ? next.value[1] : Math.max(...values)
  const [lo, hi] = [Math.min(...values), Math.max(top, ...values)]
  const interval = [5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((s) => (hi - lo) / s <= 4) ?? 5000
  const near = steps.value.filter(([, v]) => v <= Math.max(top, Math.max(...values)) && v >= Math.min(...values) * 0.93)
  const tint = kind.value === 'endurance' ? C.blue : C.orange
  return {
    ...base({ grid: { left: 0, right: 14, top: 22, bottom: 0, containLabel: true } }),
    tooltip: dateTip((v) => num(v)),
    xAxis: timeAxis(daysBetween(points.value[0][0], points.value.at(-1)[0])),
    yAxis: yAxis((v) => num(v), { interval, min: Math.floor(lo / interval) * interval, max: Math.ceil(hi / interval) * interval }),
    series: glow(kind.value === 'endurance' ? 'Endurance' : 'Côte', points.value, tint, { width: 3, area: 0.22, pulse: true,
      markLine: kind.value === 'endurance' ? { silent: true, symbol: 'none', lineStyle: { color: alpha(C.gold, 0.55), type: [4, 5] }, label: { position: 'insideEndTop', color: C.gold, fontSize: 12, formatter: (p) => p.name }, data: near.map(([k, v]) => ({ name: NAMES[k], yAxis: v })) } : undefined }),
  }
})
</script>

<template>
  <HudPanel title="Scores Garmin">
    <template #actions><Segmented v-model="kind" :options="KINDS" label="Score" /></template>
    <p><b class="num">{{ num(now) }}</b> <span v-if="next" class="muted small">encore {{ num(next[1] - now) }} points avant « {{ NAMES[next[0]] }} »</span><span v-else-if="kind === 'hill'" class="muted small">capacité à courir en côte, sur 100</span></p>
    <Chart :option="option" :height="210" fill label="Score Garmin dans le temps" />
  </HudPanel>
</template>

<style scoped>b { font-size: 30px; font-weight: 500; margin-right: 8px; }</style>
