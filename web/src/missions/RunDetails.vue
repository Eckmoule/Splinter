<script setup>
// Détail de la sortie affichée sur la carte : kilomètres, zones cardiaques, fractions, place dans l'historique.
import { computed } from 'vue'
import { C, alpha, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { THERMAL, css, gradient, ramp } from '../lib/colors'
import { clock, duration, num, pace, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ run: Object })
const heat = ramp(THERMAL)
const splits = computed(() => props.run.splits.filter((k) => k.pace_s && k.m >= 200))
const hrRange = computed(() => { const v = splits.value.map((k) => k.hr).filter(Boolean); return [Math.min(...v), Math.max(...v)] })
const hrColor = (hr) => css(heat(hr ? 0.08 + 0.84 * ((hr - hrRange.value[0]) / Math.max(1, hrRange.value[1] - hrRange.value[0])) : 0))
const option = computed(() => {
  const s = splits.value
  const climb = Math.max(20, ...s.map((k) => Math.max(k.up ?? 0, k.down ?? 0)))
  const slow = Math.max(...s.map((k) => k.pace_s))
  const fast = Math.min(...s.map((k) => k.pace_s))
  const [low, high] = [(1000 / slow) * 0.72, (1000 / fast) * 1.04]
  // allures rondes : l'axe est en vitesse, ses graduations tomberaient sur 6:09 ou 11:07
  const round = []
  for (const p of [180, 210, 240, 270, 300, 330, 360, 420, 480, 600, 720, 900, 1200, 1800]) {
    const v = 1000 / p
    if (v > low && v < high && (!round.length || round.at(-1).yAxis - v > (high - low) * 0.13)) round.push({ yAxis: v, name: pace(p) })
  }
  const axis = { type: 'category', data: s.map((k) => k.km), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } } }
  return {
    ...base({ grid: [{ left: 46, right: 8, top: 12, height: '60%' }, { left: 46, right: 8, bottom: 22, height: '23%' }] }),
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    tooltip: tooltip((items) => {
      const k = s[items[0].dataIndex]
      return bubble(`Kilomètre ${k.km}${k.m < 950 ? ` (${num(k.m)} m)` : ''}`, row(C.gold, 'Allure', `${pace(k.pace_s)} /km`) + row(hrColor(k.hr), 'FC moyenne', `${num(k.hr)} bpm`) + row(C.orange, 'Montée', `${num(k.up)} m`) + row(C.cyan, 'Descente', `${num(k.down)} m`))
    }, { axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(126,220,255,.06)' } } }),
    xAxis: [{ ...axis, gridIndex: 0, axisLabel: { show: false } }, { ...axis, gridIndex: 1, axisLabel: { color: C.ink3, hideOverlap: true, formatter: (v) => `${v}` } }],
    yAxis: [
      yAxis(() => '', { gridIndex: 0, min: low, max: high, splitLine: { show: false } }),
      yAxis((v) => (v ? `${num(Math.abs(v))} m` : ''), { gridIndex: 1, min: -climb, max: climb, interval: climb }),
    ],
    series: [
      { type: 'bar', barCategoryGap: '18%', markLine: { silent: true, symbol: 'none', lineStyle: { color: C.grid, type: 'solid' }, label: { position: 'start', color: C.ink3, formatter: (p) => p.name }, data: round }, data: s.map((k) => ({ value: 1000 / k.pace_s, itemStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: hrColor(k.hr) }, { offset: 1, color: hrColor(k.hr).replace('rgb(', 'rgba(').replace(')', ',.22)') }] }, borderRadius: [5, 5, 0, 0] } })) },
      { type: 'bar', xAxisIndex: 1, yAxisIndex: 1, stack: 'd', barCategoryGap: '18%', data: s.map((k) => k.up), itemStyle: { color: alpha(C.orange, 0.85), borderRadius: [3, 3, 0, 0] } },
      { type: 'bar', xAxisIndex: 1, yAxisIndex: 1, stack: 'd', data: s.map((k) => -(k.down ?? 0)), itemStyle: { color: alpha(C.cyan, 0.7), borderRadius: [0, 0, 3, 3] } },
    ],
  }
})

const ZONES = ['Échauffement', 'Facile', 'Aérobie', 'Seuil', 'Maximum']
const ZONE_COLORS = ['#5f7fff', '#22c7e8', '#3df0a4', '#ffb547', '#ff4d6a']
const zones = computed(() => {
  const total = props.run.zones_s.reduce((a, b) => a + (b ?? 0), 0) || 1
  return props.run.zones_s.map((s, i) => ({ name: ZONES[i], color: ZONE_COLORS[i], s: s ?? 0, pct: (100 * (s ?? 0)) / total })).reverse()
})
const nth = (n) => (n === 1 ? '1re' : `${n}e`)
const ranks = computed(() => {
  const r = props.run.rank
  return [['route', 'plus longue', r.km], ['mont', 'en dénivelé', r.d_plus], ['feu', 'plus intense', r.load]].map(([icon, label, n]) => ({ icon, label, n, top: n <= 10, text: nth(n), share: 100 * (1 - (n - 1) / r.of) }))
})
const drift = computed(() => props.run.decoupling)
const laps = computed(() => {
  const all = props.run.laps.filter((l) => l.distance_m > 60 && l.timer_s > 10)
  const top = Math.max(...all.map((l) => l.distance_m / l.timer_s))
  return all.map((l) => ({ ...l, pace: l.timer_s / (l.distance_m / 1000), size: (100 * (l.distance_m / l.timer_s)) / top, work: l.intensity === 'active' || l.intensity === 'interval' }))
})
</script>

<template>
  <HudPanel v-if="splits.length > 1" class="span-8" title="Kilomètre par kilomètre" subtitle="Hauteur : allure. Couleur : fréquence cardiaque. Dessous : montée et descente.">
    <template #actions><span class="scale small num faint">{{ num(hrRange[0]) }}<i :style="{ background: gradient(THERMAL) }" />{{ num(hrRange[1]) }} bpm</span></template>
    <Chart :option="option" :height="330" fill label="Allure, fréquence cardiaque et dénivelé de chaque kilomètre" />
  </HudPanel>

  <div class="span-4 stack">
    <HudPanel title="Zones cardiaques" :delay="80">
      <template #actions><span v-if="run.easy_pct != null" class="small faint">{{ num(run.easy_pct) }} % en endurance facile</span></template>
      <ul class="zones">
        <li v-for="z in zones" :key="z.name"><span class="muted">{{ z.name }}</span><i><u :style="{ width: `${z.pct}%`, background: z.color, boxShadow: `0 0 14px ${z.color}` }" /></i><b class="num">{{ duration(z.s) }}</b></li>
      </ul>
    </HudPanel>
    <HudPanel title="Dans ton histoire" :delay="140">
      <ul class="ranks">
        <li v-for="r in ranks" :key="r.label" :class="{ top: r.top }"><Icon :name="r.icon" :size="20" /><strong class="num">{{ r.text }}</strong><span class="small muted">{{ r.label }}<br><span class="faint">sur {{ num(run.rank.of) }} sorties</span></span></li>
      </ul>
      <p v-if="drift != null" class="small muted drift">Dérive cardiaque : <b class="num" :class="drift > 8 ? 'watch' : 'up'">{{ signed(drift, 1) }} %</b>
        <InfoTip label="Dérive cardiaque">Entre la première et la seconde moitié, ton cœur a dû battre plus vite pour la même allure. En dessous de 5 %, ton endurance tient bien la durée ; la chaleur et le dénivelé l'augmentent.</InfoTip></p>
      <p v-if="run.reference_for.length" class="small muted">Référence à battre pour {{ run.reference_for.join(', ') }}.</p>
    </HudPanel>
  </div>

  <HudPanel v-if="laps.length > 2" class="span-12" title="Séance fractionnée" subtitle="Chaque barre est un tour : plus elle est haute, plus tu allais vite.">
    <div class="laps">
      <span v-for="l in laps" :key="l.lap" :class="{ work: l.work }" :style="{ flex: `${l.timer_s} 1 0`, '--h': `${l.size}%` }" :title="`Tour ${l.lap} : ${num(l.distance_m)} m en ${clock(l.timer_s)}, ${pace(l.pace)} /km, ${num(l.hr_avg)} bpm`"><i /><em class="small num">{{ pace(l.pace) }}</em></span>
    </div>
  </HudPanel>
</template>

<style scoped>
.scale { display: flex; align-items: center; gap: 8px; white-space: nowrap; } .scale i { width: 90px; height: 6px; border-radius: 6px; }
.zones, .ranks { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.zones li { display: grid; grid-template-columns: 104px 1fr 72px; align-items: center; gap: 12px; font-size: 14px; }
.zones i { height: 9px; border-radius: 9px; background: rgba(126, 203, 255, 0.09); } .zones u { display: block; height: 100%; min-width: 2px; border-radius: inherit; }
.zones b { font-weight: 500; text-align: right; }
.ranks { flex-direction: row; justify-content: space-between; } .ranks li { display: grid; grid-template-columns: auto 1fr; gap: 0 8px; align-items: center; line-height: 1.3; }
.ranks strong { font-size: 27px; font-weight: 500; line-height: 1.1; } .ranks span.small { grid-column: 1 / -1; } .ranks svg { color: var(--ink-3); }
.ranks .top strong, .ranks .top svg { color: var(--gold); text-shadow: 0 0 24px color-mix(in srgb, var(--gold) 60%, transparent); }
.drift { display: flex; align-items: center; gap: 6px; border-top: 1px solid var(--line); padding-top: 12px; } .drift b { font-size: 16px; font-weight: 600; }
.laps { display: flex; align-items: flex-end; gap: 3px; height: 150px; }
.laps span { position: relative; height: 100%; min-width: 4px; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; overflow: hidden; }
.laps i { width: 100%; height: calc(var(--h) - 22px); border-radius: 6px 6px 2px 2px; background: linear-gradient(rgba(126, 203, 255, 0.4), rgba(126, 203, 255, 0.08)); }
.laps .work i { background: linear-gradient(var(--accent-2), color-mix(in srgb, var(--accent) 35%, transparent)); box-shadow: 0 0 22px -6px var(--accent); }
.laps em { font-style: normal; font-size: 11.5px; color: var(--ink-3); height: 20px; white-space: nowrap; } .laps .work em { color: var(--ink); }
</style>
