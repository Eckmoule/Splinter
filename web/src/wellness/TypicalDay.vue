<script setup>
// Ta journée type, quart d'heure par quart d'heure : les 30 derniers jours mesurés, comparés aux 30 premiers.
import { computed } from 'vue'
import { C, alpha, base, bubble, glow, row, tooltip, yAxis } from '../lib/charts'
import { month, num } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import { METRICS, typical } from './day'

const props = defineProps({ land: Object, metric: String })
const DAYS = 30
const m = computed(() => METRICS[props.metric])
const n = computed(() => props.land.dates.length)
const now = computed(() => typical(props.land, Math.max(0, n.value - DAYS), n.value))
const then = computed(() => (n.value >= 3 * DAYS ? typical(props.land, 0, DAYS) : null))
const average = (list) => { const v = list.filter(Boolean).map((q) => q.mid); return v.reduce((a, b) => a + b, 0) / v.length }
const show = (v) => `${num(v)}${m.value.unit ? ` ${m.value.unit}` : ''}`
const before = computed(() => month(props.land.dates[DAYS / 2])) // milieu de la période comparée
const at = (i) => `${Math.floor(i / 4)} h ${String((i % 4) * 15).padStart(2, '0')}`
const option = computed(() => {
  const pick = (list, k) => list.map((q) => (q ? q[k] : null))
  const quiet = { type: 'line', showSymbol: false, smooth: 0.3, silent: true, lineStyle: { opacity: 0 }, emphasis: { disabled: true } }
  return {
    ...base(),
    tooltip: tooltip((items) => {
      const i = items[0].dataIndex
      const [a, b] = [now.value[i], then.value?.[i]]
      return a ? bubble(at(i), row(m.value.color, 'Ces 30 derniers jours', show(a.mid)) + row(alpha(m.value.color, 0.45), 'Plage habituelle', `${num(a.low)} à ${show(a.high)}`) + (b ? row('#9db6c8', `En ${before.value}`, show(b.mid)) : '')) : ''
    }),
    xAxis: { type: 'category', boundaryGap: false, data: now.value.map((_, i) => i), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } }, axisLabel: { color: C.ink3, interval: (i) => i % 12 === 0, formatter: (i) => `${i / 4} h` } },
    yAxis: yAxis((v) => num(v), { scale: props.metric === 'hr', max: props.metric === 'bb' ? 100 : undefined, splitNumber: 4 }),
    series: [
      { ...quiet, name: '_bas', stack: 'plage', data: pick(now.value, 'low') },
      { ...quiet, name: '_plage', stack: 'plage', data: now.value.map((q) => (q ? q.high - q.low : null)), areaStyle: { color: alpha(m.value.color, 0.15) } },
      ...(then.value ? [{ name: 'avant', type: 'line', showSymbol: false, smooth: 0.3, silent: true, data: pick(then.value, 'mid'), lineStyle: { width: 1.8, type: [5, 5], color: '#9db6c8' } }] : []),
      ...glow('maintenant', pick(now.value, 'mid'), m.value.color, { width: 3, smooth: 0.3, z: 5 }),
    ],
  }
})
</script>

<template>
  <HudPanel title="Ta journée type" :subtitle="`${m.label}, quart d'heure par quart d'heure`">
    <template #actions>
      <span class="key small"><i :style="{ background: m.color }" />30 derniers jours</span>
      <span class="key small"><i class="band" :style="{ background: m.color }" />plage habituelle</span>
      <span v-if="then" class="key small"><i class="dash" />{{ before }}</span>
    </template>
    <Chart :option="option" :height="280" fill :label="`Journée type : ${m.label}`" />
    <p class="small muted"><template v-if="then">En moyenne sur 24 h : <b>{{ show(average(now)) }}</b> maintenant, {{ show(average(then)) }} en {{ before }}.</template><template v-else>Une comparaison avec tes débuts apparaîtra dès que Garmin aura rendu assez d'archives.</template></p>
  </HudPanel>
</template>

<style scoped>
.key { display: inline-flex; align-items: center; gap: 7px; color: var(--ink-2); white-space: nowrap; margin-left: 8px; } i { width: 16px; height: 3px; border-radius: 3px; } .band { height: 10px; opacity: 0.3; } .dash { background: repeating-linear-gradient(90deg, #9db6c8 0 4px, transparent 4px 7px); }
b { color: var(--ink); font-weight: 600; }
</style>
