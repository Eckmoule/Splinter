<script setup>
// Volume mois par mois, découpé entre endurance facile et effort soutenu.
import { computed, ref } from 'vue'
import { C, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { MONTHS, month, num, plural } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ months: Array, easyHr: Number })
const METRICS = [{ id: 'km', label: 'Distance' }, { id: 'd_plus', label: 'Dénivelé' }, { id: 'hours', label: 'Heures' }]
const UNIT = { km: 'km', d_plus: 'm D+', hours: 'h' }
const metric = ref('km')
const option = computed(() => {
  const part = (easy) => props.months.map((m) => { const k = (m.easy_pct ?? 0) / 100; return +(m[metric.value] * (easy ? k : 1 - k)).toFixed(2) })
  const shade = (a, b) => ({ type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: a }, { offset: 1, color: b }] })
  return {
    ...base(),
    tooltip: tooltip((items) => {
      const m = props.months[items[0].dataIndex]
      return bubble(month(`${m.month}-01`), row(C.ink2, 'Total', `${num(m[metric.value], metric.value === 'hours' ? 1 : 0)} ${UNIT[metric.value]}`) + row(C.mint, 'En endurance facile', `${num(m.easy_pct)} %`)
        + `<div style="margin-top:5px;font-size:12px;color:${C.ink3}">${plural(m.runs, 'sortie')}, la plus longue : ${num(m.longest, 1)} km</div>`)
    }, { axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(126,220,255,.06)' } } }),
    xAxis: { type: 'category', data: props.months.map((m) => m.month), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } },
      axisLabel: { color: C.ink3, hideOverlap: true, formatter: (v) => { const [y, m] = v.split('-'); return m === '01' ? `{y|${y}}` : MONTHS[m - 1] }, rich: { y: { color: C.ink, fontWeight: 600, fontSize: 13 } } } },
    yAxis: yAxis((v) => num(v), { splitNumber: 4 }),
    series: [
      { name: 'Facile', type: 'bar', stack: 'v', data: part(true), barWidth: '56%', itemStyle: { color: shade(C.mint, '#128a6a') } },
      { name: 'Soutenu', type: 'bar', stack: 'v', data: part(false), itemStyle: { color: shade('#ff8a5c', '#a33a5c'), borderRadius: [6, 6, 0, 0], borderColor: '#07101c', borderWidth: 1 } },
    ],
  }
})
</script>

<template>
  <HudPanel title="Volume mois par mois">
    <template #actions><Segmented v-model="metric" :options="METRICS" label="Mesure" /></template>
    <Chart :option="option" :height="280" fill label="Volume mensuel" />
    <ul class="small muted"><li><i style="--c: var(--mint)" />Endurance facile (sous {{ easyHr }} bpm)</li><li><i style="--c: #ff8a5c" />Effort soutenu</li></ul>
  </HudPanel>
</template>

<style scoped>ul { list-style: none; display: flex; gap: 18px; flex-wrap: wrap; margin: 0; padding: 0; } i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 7px; background: var(--c); box-shadow: 0 0 10px var(--c); }</style>
