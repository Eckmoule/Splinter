<script setup>
// Temps de course par semaine : prévu (cadre) et fait (plein), sorties hors plan en plus, semaine en cours surlignée.
import { computed } from 'vue'
import { C, alpha, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import { KIND_COLORS, mins, range } from './meta'

const props = defineProps({ plan: Object })
const weeks = computed(() => props.plan.weeks)
const option = computed(() => {
  const ws = weeks.value
  const started = (w) => w.start <= props.plan.today
  const color = (w) => KIND_COLORS[w.kind] ?? KIND_COLORS.normal
  const top = Math.ceil(Math.max(...ws.map((w) => Math.max(w.planned_min, w.done_min + w.off_min))) / 60) * 60
  const now = ws.find((w) => w.n === props.plan.current)
  return {
    ...base({ grid: { left: 0, right: 6, top: 14, bottom: 0, containLabel: true } }),
    tooltip: tooltip((items) => {
      const w = ws[items[0].dataIndex]
      return bubble(`Semaine ${w.n} · ${range(w.start, w.end)}${w.label ? ` · ${w.label}` : ''}`,
        row(color(w), 'Prévu', mins(w.planned_min)) + (started(w) ? row(C.ink, 'Fait', mins(w.done_min)) : '') + (w.off_min ? row(C.violet, 'Hors plan', mins(w.off_min)) : ''))
    }, { axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(126,203,255,.06)' } } }),
    xAxis: { type: 'category', data: ws.map((w) => `S${w.n}`), axisLine: { lineStyle: { color: C.axis } }, axisTick: { show: false }, axisLabel: { color: C.ink3 } },
    yAxis: yAxis((v) => (v ? `${v / 60}h` : '0'), { max: top, interval: 60 }),
    series: [
      { name: 'Prévu', type: 'bar', barWidth: '58%', barGap: '-100%', z: 1, silent: true,
        data: ws.map((w) => ({ value: w.planned_min, itemStyle: { color: alpha(color(w), 0.1), borderColor: alpha(color(w), 0.75), borderWidth: 1.2, borderRadius: 5 } })),
        ...(now ? { markArea: { silent: true, itemStyle: { color: 'rgba(184,243,74,.07)' }, data: [[{ xAxis: `S${now.n}` }, { xAxis: `S${now.n}` }]] } } : {}) },
      { name: 'Fait', type: 'bar', stack: 'fait', barWidth: '58%', z: 2,
        data: ws.map((w) => (started(w) ? { value: w.done_min, itemStyle: { color: { type: 'linear', x: 0, y: 1, x2: 0, y2: 0, colorStops: [{ offset: 0, color: alpha(color(w), 0.55) }, { offset: 1, color: color(w) }] }, shadowColor: color(w), shadowBlur: 10, borderRadius: 5 } } : null)) },
      { name: 'Hors plan', type: 'bar', stack: 'fait', barWidth: '58%', z: 2,
        data: ws.map((w) => (w.off_min ? { value: w.off_min, itemStyle: { color: alpha(C.violet, 0.45), borderRadius: 5 } } : null)) },
    ],
  }
})
</script>

<template>
  <HudPanel title="Temps de course" subtitle="Par semaine : prévu, fait, et hors plan en violet" :delay="100" class="chart">
    <Chart :option="option" :height="220" fill label="Temps de course prévu et fait, semaine par semaine" />
  </HudPanel>
</template>

<style scoped>
.chart { min-height: 300px; }
</style>
