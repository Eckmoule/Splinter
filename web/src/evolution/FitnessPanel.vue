<script setup>
// Charge d'entraînement depuis le début : fond et fatigue, fraîcheur dessous, courses en repère.
import { computed, ref } from 'vue'
import { C, alpha, base, bubble, glow, row, timeAxis, tooltip, yAxis } from '../lib/charts'
import { day, daysBetween, num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ fitness: Array, races: Array })
const PERIODS = [{ id: 0, label: 'Tout' }, { id: 365, label: '1 an' }, { id: 120, label: '4 mois' }]
const period = ref(0)
const shown = computed(() => (period.value ? props.fitness.slice(-period.value) : props.fitness))
const option = computed(() => {
  const f = shown.value
  const span = daysBetween(f[0][0], f.at(-1)[0])
  const flags = props.races.filter((r) => r.date >= f[0][0])
  const mark = {
    silent: true, symbol: ['none', 'circle'], symbolSize: 6, lineStyle: { color: alpha(C.gold, 0.6), type: 'solid', width: 1 },
    label: { show: span < 420, rotate: 90, color: C.gold, fontSize: 11, position: 'insideEndTop', formatter: (p) => p.name }, data: flags.map((r) => ({ name: r.name, xAxis: r.date })),
  }
  return {
    ...base({ grid: [{ left: 40, right: 14, top: 14, height: '62%' }, { left: 40, right: 14, bottom: 24, height: '22%' }] }),
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    tooltip: tooltip((items) => {
      const i = items[0].dataIndex
      const [d, ctl, atl, tsb] = f[i] ?? []
      const race = props.races.find((r) => r.date === d)
      return d ? bubble(day(d), row(C.cyan, 'Fond', num(ctl)) + row(C.orange, 'Fatigue', num(atl)) + row(C.mint, 'Fraîcheur', signed(tsb)) + (race ? `<div style="margin-top:5px;color:${C.gold}">${race.name}</div>` : '')) : ''
    }),
    xAxis: [timeAxis(span, { gridIndex: 0, axisLabel: { show: false } }), timeAxis(span, { gridIndex: 1 })],
    yAxis: [yAxis((v) => num(v), { gridIndex: 0, splitNumber: 4 }), yAxis((v) => num(v), { gridIndex: 1, splitNumber: 2 })],
    series: [
      { ...glow('Fatigue', f.map((r) => [r[0], r[2]]), C.orange, { width: 1.2 })[0], lineStyle: { width: 1.2, color: alpha(C.orange, 0.75) } },
      ...glow('Fond', f.map((r) => [r[0], r[1]]), C.cyan, { width: 3.2, area: 0.3, pulse: true, z: 6, markLine: mark }),
      { name: 'Fraîcheur', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, barCategoryGap: '0%', data: f.map((r) => [r[0], r[3]]), itemStyle: { color: (p) => alpha(p.value[1] >= 0 ? C.mint : p.value[1] < -25 ? C.bad : C.warn, 0.7) } },
    ],
  }
})
</script>

<template>
  <HudPanel title="Fond, fatigue, fraîcheur" :subtitle="`${num(shown[0][1])} → ${num(shown.at(-1)[1])} de charge de fond sur la période`">
    <template #actions>
      <InfoTip label="Lecture">Le fond (bleu) est ta charge moyenne des 42 derniers jours : il monte avec la régularité. La fatigue (orange) réagit en une semaine. Dessous, la fraîcheur : verte, tes jambes sont fraîches ; jaune ou rouge, tu accumules de la fatigue. Les traits dorés sont tes courses.</InfoTip>
      <Segmented v-model="period" :options="PERIODS" label="Période" />
    </template>
    <Chart :option="option" :height="340" fill label="Fond, fatigue et fraîcheur dans le temps" />
    <ul class="small muted"><li><i style="--c: var(--cyan)" />Fond</li><li><i style="--c: var(--orange)" />Fatigue</li><li><i style="--c: var(--mint)" />Fraîcheur</li><li><i style="--c: var(--gold)" />Course</li></ul>
  </HudPanel>
</template>

<style scoped>ul { list-style: none; display: flex; gap: 18px; flex-wrap: wrap; margin: 0; padding: 0; } i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 7px; background: var(--c); box-shadow: 0 0 10px var(--c); }</style>
