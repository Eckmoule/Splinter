<script setup>
// Toi contre toi : ton fond face à celui des mêmes dates l'an dernier, et le duel de la semaine.
import { computed } from 'vue'
import { C, alpha, base, bubble, glow, row, timeAxis, tooltip, yAxis } from '../lib/charts'
import { DAYS, addDays, day, dayShort, daysBetween, fixed, num, plural, toDate } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ mirror: Object })
const NOW = 'Toi'
const THEN = "Toi, l'an dernier"
const lastYear = computed(() => +props.mirror.today.slice(0, 4) - 1)
const ahead = computed(() => props.mirror.gap >= 0)

const option = computed(() => {
  const m = props.mirror
  const races = new Map(m.races.map((r) => [r.date, r]))
  const goals = new Map(m.goals.map((g) => [g.date, g]))
  const thenAt = new Map(m.then)
  return {
    ...base({ grid: { left: 0, right: 14, top: 28, bottom: 0, containLabel: true } }),
    tooltip: tooltip((items) => {
      const iso = items[0]?.value?.[0] ?? items[0]?.axisValue
      if (!iso) return ''
      const lines = items.filter((i) => !i.seriesName.startsWith('_') && i.value?.[1] != null).map((i) => row(i.seriesName === NOW ? C.cyan : C.violet, i.seriesName, num(i.value[1], 1)))
      const race = races.get(iso)
      const goal = goals.get(iso)
      if (race) lines.push(row(C.violet, `${race.name} (${dayShort(race.real_date)})`, `${num(race.km, 1)} km`))
      if (goal) lines.push(row(C.gold, goal.name, 'objectif'))
      return bubble(`${day(iso)} · l'an dernier : ${dayShort(addDays(iso, -364))}`, lines.join(''))
    }),
    xAxis: timeAxis(daysBetween(m.start, m.end), { min: m.start, max: m.end }),
    yAxis: yAxis((v) => num(v), { splitNumber: 4, name: 'Fond', nameTextStyle: { color: C.ink3, align: 'left' } }),
    series: [
      ...glow(THEN, m.then, C.violet, {
        area: 0.1, lineStyle: { width: 2, color: C.violet, type: [6, 5] },
        markLine: {
          symbol: 'none', silent: true,
          data: [
            { xAxis: m.today, lineStyle: { color: alpha('#ffffff', 0.55), type: 'solid', width: 1 }, label: { formatter: "Aujourd'hui", color: C.ink2, position: 'end', fontSize: 11.5 } },
            ...m.goals.map((g) => ({ xAxis: g.date, lineStyle: { color: alpha(C.gold, g.main ? 0.9 : 0.45), type: [4, 4], width: g.main ? 1.6 : 1 }, label: { show: g.main || window.innerWidth >= 860, formatter: g.name, color: C.gold, position: 'insideEndTop', fontSize: 11.5, fontWeight: g.main ? 600 : 400 } })), // sur téléphone, seul l'objectif principal est nommé
          ],
        },
      }),
      ...glow(NOW, m.now, C.cyan, { width: 3.2, pulse: true, z: 6, area: 0.16 }),
      {
        name: '_courses', type: 'scatter', z: 7, data: m.races.map((r) => [r.date, thenAt.get(r.date) ?? r.ctl]), symbolSize: 10, silent: true,
        itemStyle: { color: C.violet, borderColor: '#0a1624', borderWidth: 2, shadowBlur: 10, shadowColor: C.violet },
      },
    ],
  }
})

const week = computed(() => props.mirror.week)
const span = computed(() => {
  const [a, b] = [toDate(week.value.from), toDate(week.value.to)]
  return week.value.from === week.value.to ? `${DAYS[a.getDay()]} ${dayShort(week.value.from)}` : `${DAYS[a.getDay()]} ${a.getDate()} → ${DAYS[b.getDay()]} ${dayShort(week.value.to)}`
})
const show = (r, v) => (v == null ? '–' : r.digits ? fixed(v, r.digits) : num(v))
const MARK = { toi: ['✓', 'up', 'Gagné'], passe: ['✗', 'down', 'Perdu'], egal: ['=', 'faint', 'Égalité'] }
const season = computed(() => props.mirror.season)
</script>

<template>
  <HudPanel title="Toi contre toi" live :delay="120">
    <template #actions>
      <InfoTip label="Principe">Ton fond (ta charge moyenne des 6 dernières semaines) comparé à celui des mêmes dates il y a 52 semaines. La courbe de l'an dernier continue après aujourd'hui : tu vois où tu en étais à la même époque, et les courses que tu avais courues. Le duel compare ta semaine en cours aux mêmes jours de la semaine, l'an dernier.</InfoTip>
    </template>
    <div class="grid">
      <div class="curve">
        <p class="lead"><b :class="ahead ? 'up' : 'watch'">{{ ahead ? 'En avance' : 'En retard' }}</b> de {{ num(Math.abs(mirror.gap), 1) }} point{{ Math.abs(mirror.gap) >= 2 ? 's' : '' }} de fond sur ton toi de l'an dernier
          <span class="faint num">({{ num(mirror.ctl_now, 1) }} contre {{ num(mirror.ctl_then, 1) }} le {{ dayShort(addDays(mirror.today, -364)) }} {{ lastYear }})</span>.</p>
        <p v-if="mirror.prep" class="small muted">À J-{{ mirror.prep.days_left }} de <b>{{ mirror.prep.goal }}</b> : {{ num(mirror.prep.now, 1) }} de fond, contre {{ num(mirror.prep.then, 1) }} à J-{{ mirror.prep.days_left }} de {{ mirror.prep.ref }}.</p>
        <p class="legend small"><span><i style="background: var(--cyan)" />Toi</span><span><i class="dash" />Toi, l'an dernier</span><span><i class="dot" />Tes courses de l'an dernier</span><span><i class="goal" />Tes objectifs</span></p>
        <Chart :option="option" :height="260" fill label="Ton fond cette année et aux mêmes dates l'an dernier" />
      </div>
      <div class="duel">
        <h4>Duel de la semaine</h4>
        <p class="small faint">{{ span }}, contre les mêmes jours de {{ lastYear }}</p>
        <div class="score" :class="week.result">
          <span><b class="num">{{ week.me }}</b><small>toi</small></span><i>–</i><span><b class="num">{{ week.past }}</b><small>l'an dernier</small></span>
        </div>
        <table>
          <thead><tr><td /><th>Toi</th><th>{{ lastYear }}</th><td /></tr></thead>
          <tbody>
            <tr v-for="r in week.rows" :key="r.key">
              <td class="muted">{{ r.label }}</td>
              <td class="num"><b>{{ show(r, r.now) }}</b> <small v-if="r.now != null">{{ r.unit }}</small></td>
              <td class="num faint">{{ show(r, r.then) }}</td>
              <td class="mark" :class="MARK[r.winner]?.[1] ?? 'faint'" :title="MARK[r.winner]?.[2] ?? 'Pas assez de mesures'">{{ MARK[r.winner]?.[0] ?? '–' }}</td>
            </tr>
          </tbody>
        </table>
        <p class="small muted">Depuis janvier, semaine après semaine : <b class="up">{{ plural(season.win, 'victoire') }}</b>, {{ plural(season.draw, 'nul', 'nuls') }}, <b class="down">{{ plural(season.loss, 'défaite') }}</b><template v-if="season.streak >= 2"> · {{ season.streak }} victoires d'affilée</template>.</p>
      </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.grid { flex: 1; display: grid; grid-template-columns: minmax(0, 1.75fr) minmax(280px, 1fr); gap: 28px; }
.curve { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.lead { font-size: 17px; color: var(--ink-2); }
.lead b { font-weight: 600; }
b { font-weight: 500; }
.legend { display: flex; gap: 4px 16px; flex-wrap: wrap; color: var(--ink-2); margin-top: 4px; }
.legend i { display: inline-block; width: 16px; height: 3px; border-radius: 3px; margin-right: 7px; vertical-align: middle; }
.legend .dash { background: repeating-linear-gradient(90deg, var(--violet) 0 5px, transparent 5px 9px); }
.legend .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--violet); box-shadow: 0 0 8px var(--violet); }
.legend .goal { width: 2px; height: 12px; background: var(--gold); }
.duel { display: flex; flex-direction: column; gap: 6px; padding-left: 26px; border-left: 1px solid var(--line); min-width: 0; }
h4 { margin: 0; font-size: 19px; font-weight: 500; }
.score { display: flex; align-items: center; justify-content: center; gap: 18px; margin: 8px 0 6px; }
.score span { display: flex; flex-direction: column; align-items: center; line-height: 1; }
.score b { font-size: 48px; font-weight: 600; }
.score small { font-size: 12px; color: var(--ink-3); margin-top: 4px; }
.score i { font-style: normal; font-size: 30px; color: var(--ink-3); }
.score.win span:first-child b, .score.loss span:last-child b { color: var(--mint); text-shadow: 0 0 22px color-mix(in srgb, var(--mint) 55%, transparent); }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: right; font-weight: 400; color: var(--ink-3); font-size: 12.5px; padding: 4px 0 4px 10px; }
td { padding: 6px 0 6px 10px; border-top: 1px solid var(--line); text-align: right; white-space: nowrap; }
thead td { border: 0; }
td:first-child { text-align: left; padding-left: 0; }
td small { color: var(--ink-3); }
.mark { width: 22px; text-align: center; font-weight: 600; font-size: 15px; }
@media (max-width: 1280px) { .grid { grid-template-columns: minmax(0, 1fr); } .duel { padding-left: 0; border-left: 0; border-top: 1px solid var(--line); padding-top: 16px; } }
</style>
