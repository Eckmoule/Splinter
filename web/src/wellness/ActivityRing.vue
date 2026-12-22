<script setup>
// Anneau d'activité : les minutes de la semaine face aux 150 minutes de l'OMS (une minute intense compte double).
import { computed } from 'vue'
import { C, alpha, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { DAYS, addDays, dayShort, num, plural, toDate } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import RingGauge from '../ui/RingGauge.vue'

const props = defineProps({ activity: Object })
const week = computed(() => props.activity.week)
const pct = computed(() => Math.min(100, (100 * week.value.total) / props.activity.goal))
const left = computed(() => Math.max(0, props.activity.goal - week.value.total))
const option = computed(() => {
  const weeks = props.activity.weeks
  return {
    ...base({ grid: { left: 0, right: 6, top: 14, bottom: 0, containLabel: true } }),
    tooltip: tooltip((items) => {
      const w = weeks[items[0]?.dataIndex]
      return w ? bubble(`Semaine du ${dayShort(w.monday)}`, [row(C.cyan, 'Modérées', `${num(w.moderate)} min`), row(C.rose ?? '#ff6aa2', 'Intenses (×2)', `${num(w.vigorous)} min`), row('#ffffff', 'Total', `${num(w.total)} / ${props.activity.goal}`)].join('')) : ''
    }, { trigger: 'axis' }),
    xAxis: { type: 'category', data: weeks.map((w) => w.monday), axisLabel: { show: false }, axisLine: { show: false }, axisTick: { show: false } },
    yAxis: yAxis((v) => num(v), { splitNumber: 3, splitLine: { show: false } }),
    series: [{
      type: 'bar', data: weeks.map((w) => ({ value: w.total, itemStyle: { color: w.total >= props.activity.goal ? alpha(C.mint, 0.9) : alpha(C.cyan, 0.4), borderRadius: [3, 3, 0, 0] } })), barWidth: '64%',
      markLine: { silent: true, symbol: 'none', data: [{ yAxis: props.activity.goal, lineStyle: { color: alpha('#ffffff', 0.55), type: [4, 4] }, label: { formatter: 'OMS : 150', color: C.ink2, position: 'insideEndTop', fontSize: 11 } }] },
    }],
  }
})
const days = computed(() => {
  const known = new Map(props.activity.week_days.map((d) => [d.date, d]))
  return Array.from({ length: 7 }, (_, j) => {
    const iso = addDays(week.value.monday, j)
    const d = known.get(iso)
    return { date: iso, label: DAYS[toDate(iso).getDay()], future: !d, vigorous: d?.vigorous ?? 0, steps: d?.steps ?? 0, total: d ? (d.moderate ?? 0) + 2 * (d.vigorous ?? 0) : 0 }
  })
})
</script>

<template>
  <HudPanel title="Anneau d'activité" subtitle="Tes minutes d'activité de la semaine, face aux 150 minutes recommandées par l'OMS" :delay="100">
    <template #actions>
      <InfoTip label="Les minutes d'activité">Ta montre compte les minutes d'activité modérée (marche rapide, footing tranquille) et intense (course soutenue, côtes). L'OMS recommande au moins 150 minutes modérées par semaine ; une minute intense en vaut deux. La semaine commence le lundi.</InfoTip>
    </template>
    <div class="top">
      <RingGauge :value="pct" :size="170" :from="'#35d7ff'" :to="'#35f0b8'" label="Minutes d'activité de la semaine">
        <strong class="num">{{ num(week.total) }}</strong><span class="small faint">sur {{ activity.goal }} min</span>
      </RingGauge>
      <div class="facts">
        <p v-if="left" class="muted">Encore <b>{{ plural(left, 'minute') }}</b> pour boucler la semaine.</p>
        <p v-else class="up">Semaine bouclée !</p>
        <p class="small muted"><b class="num">{{ num(week.moderate) }}</b> min modérées · <b class="num">{{ num(week.vigorous) }}</b> min intenses</p>
        <p class="small muted">Série en cours : <b>{{ plural(activity.streak, 'semaine') }}</b> d'affilée · record : {{ plural(activity.best_streak, 'semaine') }}</p>
        <p class="small muted">Sur un an : {{ activity.weeks_done }} semaines réussies sur {{ activity.weeks_counted }}</p>
        <ul class="days">
          <li v-for="d in days" :key="d.date" :class="{ future: d.future }" :title="d.future ? '' : `${num(d.total)} min (dont ${num(d.vigorous)} intenses), ${num(d.steps)} pas`"><i :style="{ height: `${Math.min(100, d.total)}%` }" /><span class="small faint">{{ d.label.slice(0, 1).toUpperCase() }}</span></li>
        </ul>
      </div>
    </div>
    <Chart :option="option" :height="120" label="Minutes d'activité des 26 dernières semaines" />
    <ul class="extra">
      <li><span class="small muted">Pas aujourd'hui</span><b class="num">{{ activity.steps_today != null ? num(activity.steps_today) : '–' }}</b><small class="faint">moyenne 7 jours : {{ num(activity.steps_avg7 ?? 0) }}</small></li>
      <li><span class="small muted">Calories actives de la semaine</span><b class="num">{{ num(activity.kcal_week) }} kcal</b><small class="faint">soit {{ num(activity.pizzas_week, 1) }} pizza{{ activity.pizzas_week >= 2 ? 's' : '' }} 🍕</small></li>
    </ul>
  </HudPanel>
</template>

<style scoped>
.top { display: flex; align-items: center; gap: 20px; }
.top strong { font-size: 40px; font-weight: 600; line-height: 1; }
.facts { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.facts p { margin: 0; } .facts b { font-weight: 500; color: var(--ink); }
.days { list-style: none; margin: 6px 0 0; padding: 0; display: flex; gap: 6px; height: 54px; align-items: flex-end; }
.days li { flex: 1; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 3px; }
.days li.future i { background: var(--line); box-shadow: none; }
.days i { width: 100%; max-width: 22px; min-height: 2px; border-radius: 4px 4px 2px 2px; background: linear-gradient(var(--mint), var(--cyan)); box-shadow: 0 0 10px -2px var(--mint); }
.extra { list-style: none; margin: 8px 0 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.extra li { display: flex; flex-direction: column; line-height: 1.25; }
.extra b { font-weight: 500; font-size: 19px; }
@media (max-width: 860px) { .top { flex-direction: column; align-items: stretch; } }
</style>
