<script setup>
// Nuage de mesures et sa tendance dans le temps. `points` : [[date, valeur, id?, note?]] ; `trend` : [[date, valeur]]
import { computed } from 'vue'
import { C, alpha, base, bubble, glow, row, timeAxis, tooltip, yAxis } from '../lib/charts'
import { day, daysBetween, fixed, num } from '../lib/format'
import { go } from '../lib/router'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({
  title: String, subtitle: String, points: Array, trend: Array, color: { type: String, default: C.cyan }, to: String, unit: { type: String, default: '' },
  digits: { type: Number, default: 0 }, better: { type: String, default: 'up' }, height: { type: Number, default: 250 }, name: { type: String, default: 'Mesure' }, domain: String, delay: Number, summary: Object, // ligne « avant / maintenant » correspondante
})
const show = (v) => `${props.digits ? fixed(v, props.digits) : num(v)}${props.unit ? ` ${props.unit}` : ''}`
const curve = computed(() => props.trend ?? props.points)
const ends = computed(() => (props.summary ? [props.summary.start, props.summary.now] : [curve.value[0][1], curve.value.at(-1)[1]]))
const improved = computed(() => (props.better === 'up' ? ends.value[1] >= ends.value[0] : ends.value[1] <= ends.value[0]))
const option = computed(() => ({
  ...base(),
  tooltip: props.trend
    ? tooltip((p) => (p.seriesName !== 'points' ? '' : bubble(day(p.value[0]), row(props.color, props.name, show(p.value[1])) + (p.value[3] ? `<div style="margin-top:4px;font-size:12px;color:${C.ink3}">${p.value[3]}</div>` : ''))), { trigger: 'item' })
    : tooltip((items) => { const i = items.find((x) => !x.seriesName.startsWith('_')); return i ? bubble(day(i.value[0]), row(props.to ?? props.color, props.name, show(i.value[1]))) : '' }),
  xAxis: timeAxis(daysBetween(curve.value[0][0], curve.value.at(-1)[0])),
  yAxis: yAxis((v) => num(v, props.digits), { scale: true, splitNumber: 4 }),
  series: [
    ...(props.trend ? [{ name: 'points', type: 'scatter', data: props.points, symbolSize: 7, cursor: 'pointer', itemStyle: { color: alpha(props.color, 0.34) }, emphasis: { scale: 1.8, itemStyle: { color: props.color, shadowBlur: 14, shadowColor: props.color } } }] : []),
    ...glow(props.trend ? '_tendance' : props.name, curve.value, props.color, { to: props.to, width: 3.4, area: 0.16, smooth: 0.35, pulse: true, z: 5, silent: !!props.trend }),
  ],
}))
const open = (p) => { if (p.value?.[2]) go(`missions/${p.value[2]}`) }
</script>

<template>
  <HudPanel :title="title" :subtitle="subtitle" :domain="domain" :delay="delay">
    <template #actions><span class="ends num"><span class="faint">{{ show(ends[0]) }}</span> → <b :class="improved ? 'up' : 'watch'">{{ show(ends[1]) }}</b></span></template>
    <Chart :option="option" :height="height" fill :label="title" @pick="open" />
    <p class="small muted"><slot /></p>
  </HudPanel>
</template>

<style scoped>.ends { font-size: 16px; white-space: nowrap; } b { font-weight: 600; font-size: 19px; }</style>
