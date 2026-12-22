<script setup>
// Les dernières 48 heures : FC en haut ; énergie et stress en bas, sur la même échelle de 0 à 100.
import { computed } from 'vue'
import { C, alpha, base, bubble, fade, glow, row, tooltip, yAxis } from '../lib/charts'
import { DAYS, addDays, cap, num, toDate } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ flow: Object })
const PER_DAY = 288
const last = computed(() => props.flow.hr.findLastIndex((v) => v != null))
const label = (i) => {
  const d = toDate(addDays(props.flow.start, Math.floor(i / PER_DAY)))
  const m = (i % PER_DAY) * 5
  return `${cap(DAYS[d.getDay()])} ${Math.floor(m / 60)} h${m % 60 ? ` ${String(m % 60).padStart(2, '0')}` : ''}`
}
const stressColor = (v) => alpha(v > 75 ? C.bad : v > 50 ? C.orange : v > 25 ? C.warn : C.blue, 0.75)

const option = computed(() => {
  const f = props.flow
  const xs = f.hr.map((_, i) => i)
  const axis = (gridIndex, show) => ({
    type: 'category', data: xs, gridIndex, boundaryGap: false, axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } },
    axisLabel: {
      show, color: C.ink3, interval: (i) => i % 72 === 0,
      formatter: (i) => (i % PER_DAY === 0 ? `{b|${label(+i).split(' ')[0]}}` : `${((i % PER_DAY) * 5) / 60} h`),
      rich: { b: { color: C.ink, fontWeight: 600 } },
    },
    splitLine: { show: true, interval: (i) => i % PER_DAY === 0, lineStyle: { color: 'rgba(126,203,255,.2)' } },
  })
  const spans = f.activities.map((a) => [
    { xAxis: a.from, name: a.km ? `${num(a.km, 1)} km` : '', itemStyle: { color: alpha(C.orange, 0.16) } }, { xAxis: Math.min(a.to, f.hr.length - 1) },
  ])
  const tint = { FC: C.rose, Énergie: C.mint, Stress: C.warn }
  return {
    ...base({ grid: [{ left: 44, right: 16, top: 22, height: '46%' }, { left: 44, right: 16, bottom: 24, height: '32%' }] }),
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    tooltip: tooltip((items) => bubble(label(items[0].axisValue), items.filter((i) => i.value != null && tint[i.seriesName])
      .map((i) => row(tint[i.seriesName], i.seriesName, num(i.value) + (i.seriesName === 'FC' ? ' bpm' : ''))).join('') || 'Pas de mesure')),
    xAxis: [axis(0, false), axis(1, true)],
    yAxis: [
      yAxis((v) => num(v), { gridIndex: 0, splitNumber: 3, min: (e) => Math.max(30, Math.floor((e.min - 5) / 10) * 10) }),
      yAxis((v) => num(v), { gridIndex: 1, min: 0, max: 100, interval: 50 }),
    ],
    series: [
      ...glow('FC', f.hr, C.rose, { area: 0.26, width: 1.8, smooth: 0.3, markArea: { silent: true, label: { color: C.orange, fontSize: 12, position: 'insideTop' }, data: spans } }),
      { name: 'Stress', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, data: f.stress, barCategoryGap: '10%', itemStyle: { color: (p) => stressColor(p.value) } },
      ...glow('Énergie', f.bb, C.mint, { width: 2.4, xAxisIndex: 1, yAxisIndex: 1, areaStyle: { color: fade(C.mint, 0.16) } }),
    ],
  }
})
</script>

<template>
  <HudPanel title="Tes 48 dernières heures" :subtitle="last >= 0 ? `Mesuré jusqu'à ${label(last).toLowerCase()}` : 'Aucune mesure récente'" domain="coeur" :delay="80">
    <template #actions>
      <ul class="leg"><li><i style="background: var(--rose)" />FC</li><li><i style="background: var(--mint)" />Énergie</li><li><i style="background: var(--warn)" />Stress</li></ul>
    </template>
    <Chart :option="option" :height="320" fill label="Fréquence cardiaque, énergie et stress des deux derniers jours" />
  </HudPanel>
</template>

<style scoped>
.leg { display: flex; gap: 14px; flex-wrap: wrap; list-style: none; margin: 0; padding: 0; font-size: 13px; color: var(--ink-2); }
i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin-right: 7px; }
</style>
