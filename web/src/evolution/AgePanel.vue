<script setup>
// Âge de forme comparé à l'âge réel : l'écart est ce que l'entraînement t'a fait gagner.
import { computed } from 'vue'
import { C, alpha, base, bubble, glow, row, timeAxis, tooltip, yAxis } from '../lib/charts'
import { day, daysBetween, num } from '../lib/format'
import Chart from '../ui/Chart.vue'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ points: Array }) // [[date, âge de forme, âge réel]]
const now = computed(() => props.points.at(-1))
const option = computed(() => ({
  ...base(),
  tooltip: tooltip((items) => { const p = props.points[items[0].dataIndex]; return bubble(day(p[0]), row(C.lime, 'Âge de forme', num(p[1], 1)) + row(C.ink3, 'Âge réel', num(p[2]))) }),
  xAxis: timeAxis(daysBetween(props.points[0][0], now.value[0])),
  yAxis: yAxis((v) => num(v), { scale: true, splitNumber: 3 }),
  series: [
    // aire entre les deux courbes : base invisible puis écart empilé
    { name: '_base', type: 'line', stack: 'gap', symbol: 'none', silent: true, lineStyle: { opacity: 0 }, data: props.points.map((p) => [p[0], p[1]]) },
    { name: '_gap', type: 'line', stack: 'gap', symbol: 'none', silent: true, lineStyle: { opacity: 0 }, areaStyle: { color: alpha(C.lime, 0.14) }, data: props.points.map((p) => [p[0], p[2] - p[1]]) },
    { name: 'Âge réel', type: 'line', step: 'end', symbol: 'none', data: props.points.map((p) => [p[0], p[2]]), lineStyle: { color: C.ink3, width: 1.5, type: [5, 5] } },
    ...glow('Âge de forme', props.points.map((p) => [p[0], p[1]]), C.mint, { to: C.lime, width: 3, pulse: true, z: 6 }),
  ],
}))
</script>

<template>
  <HudPanel title="Âge de forme">
    <p><b><CountUp :value="now[1]" :from="now[2]" :digits="0" /> ans</b> <span class="muted">{{ num(now[2] - now[1]) }} de moins que ton âge réel</span></p>
    <Chart :option="option" :height="210" fill label="Âge de forme et âge réel" />
  </HudPanel>
</template>

<style scoped>b { font-size: 36px; font-weight: 500; margin-right: 8px; color: var(--accent-2); text-shadow: 0 0 26px color-mix(in srgb, var(--accent-2) 45%, transparent); }</style>
