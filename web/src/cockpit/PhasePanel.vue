<script setup>
// Phase d'entraînement : fond, fatigue et fraîcheur, la zone de fraîcheur du jour, et leur évolution récente.
import { computed } from 'vue'
import { C, base, dateTip, glow, timeAxis, yAxis } from '../lib/charts'
import { num, plural, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ phase: Object, fitness: Array })
const ICONS = { surcharge: 'feu', recuperation: 'lune', pause: 'pause', pic: 'sommet', construction: 'evolution', reprise: 'play', decharge: 'temps', maintien: 'cible' }
const TONE = { ok: 'var(--ok)', attention: 'var(--warn)', alerte: 'var(--bad)', info: 'var(--cyan)' }
// zones de fraîcheur sur la barre, de −40 à +25 (au-delà, le repère reste au bord)
const ZONES = { surcharge: [-40, -30, C.bad], construction: [-30, -10, C.orange], entretien: [-10, 0, C.blue], pret: [0, 10, C.mint], repos: [10, 15, C.cyan], desentrainement: [15, 25, C.violet] }
const [LOW, HIGH] = [-40, 25]
const zone = computed(() => props.phase.zone)
const tint = computed(() => ZONES[zone.value.key][2])
const marker = computed(() => `${(100 * (Math.max(LOW, Math.min(HIGH, props.phase.tsb)) - LOW)) / (HIGH - LOW)}%`)
const option = computed(() => ({
  ...base({ grid: { left: 0, right: 10, top: 10, bottom: 0, containLabel: true } }),
  tooltip: dateTip((v, name) => (name === 'Fraîcheur' ? signed(v) : num(v))),
  xAxis: timeAxis(120),
  yAxis: yAxis((v) => num(v), { splitNumber: 3 }),
  series: [
    ...glow('Fond', props.fitness.map((f) => [f[0], f[1]]), C.cyan, { area: 0.28, pulse: true }),
    ...glow('Fatigue', props.fitness.map((f) => [f[0], f[2]]), C.orange, { width: 1.6 }),
    ...glow('Fraîcheur', props.fitness.map((f) => [f[0], Math.round((f[1] - f[2]) * 10) / 10]), C.mint, {
      width: 1.6, z: 4,
      markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: 'rgba(255, 255, 255, 0.28)', type: [3, 4], width: 1 }, data: [{ yAxis: 0 }] },
    }),
  ],
}))
</script>

<template>
  <HudPanel title="Phase d'entraînement" :delay="120">
    <template #actions>
      <InfoTip label="Méthode">Chaque sortie reçoit une charge : sa durée multipliée par son intensité, mesurée par ta fréquence cardiaque (les minutes à FC élevée comptent beaucoup plus). <b>Fond</b> : ta charge moyenne des 6 dernières semaines, ce que tu as construit. <b>Fatigue</b> : la même moyenne sur 7 jours, ce que tu portes encore. <b>Fraîcheur</b> : fond moins fatigue.</InfoTip>
    </template>
    <div class="head" :style="{ '--tone': TONE[phase.tone] ?? 'var(--cyan)' }">
      <span class="ico"><Icon :name="ICONS[phase.key] ?? 'cible'" :size="26" /></span>
      <strong>{{ phase.label }}</strong>
    </div>
    <p class="muted">{{ phase.text }}</p>
    <div class="zone" :style="{ '--z': tint }">
      <div class="bar" :title="`Fraîcheur : ${signed(phase.tsb)}`">
        <u v-for="(z, key) in ZONES" :key="key" :class="{ on: key === zone.key }" :style="{ flex: z[1] - z[0], background: z[2] }" />
        <i :style="{ left: marker }" />
      </div>
      <p class="name">
        <span>Zone de fraîcheur : <b>{{ zone.label }}</b></span>
        <InfoTip label="Les zones de fraîcheur">
          <span v-for="z in zone.all" :key="z.key" class="zrow"><b :style="{ color: ZONES[z.key][2] }">{{ z.label }}</b> ({{ z.span }}) : {{ z.text }}</span>
        </InfoTip>
      </p>
      <p class="small muted">{{ zone.text }} <span class="faint">Depuis {{ plural(zone.days, 'jour') }}.</span></p>
    </div>
    <dl>
      <div><dt>Fond</dt><dd class="num" style="color: var(--cyan)">{{ num(phase.ctl) }}</dd><small>{{ signed(phase.ctl - phase.ctl_28d) }} en 4 sem.</small></div>
      <div><dt>Fatigue</dt><dd class="num" style="color: var(--orange)">{{ num(phase.atl) }}</dd><small>7 derniers jours</small></div>
      <div><dt>Fraîcheur</dt><dd class="num" style="color: var(--mint)">{{ signed(phase.tsb) }}</dd><small>record de fond : {{ num(phase.peak.ctl) }}</small></div>
    </dl>
    <div class="chart">
      <span class="small faint">Fond <i style="background: var(--cyan)" />, fatigue <i style="background: var(--orange)" /> et fraîcheur <i style="background: var(--mint)" /> sur 4 mois</span>
      <Chart :option="option" :height="140" fill label="Fond, fatigue et fraîcheur des quatre derniers mois" />
    </div>
  </HudPanel>
</template>

<style scoped>
.head { display: flex; align-items: center; gap: 12px; }
strong { font-size: 30px; font-weight: 500; line-height: 1.1; }
.ico { width: 46px; height: 46px; flex: none; border-radius: 14px; display: grid; place-items: center; color: var(--tone); border: 1px solid color-mix(in srgb, var(--tone) 50%, transparent); background: color-mix(in srgb, var(--tone) 14%, transparent); box-shadow: 0 0 26px -8px var(--tone); }
.zone { display: flex; flex-direction: column; gap: 4px; }
.bar { position: relative; display: flex; gap: 3px; height: 8px; margin: 6px 0 6px; }
.bar u { border-radius: 4px; opacity: 0.32; }
.bar u.on { opacity: 1; box-shadow: 0 0 14px var(--z); }
.bar i { position: absolute; top: -5px; width: 18px; height: 18px; margin-left: -9px; border-radius: 50%; background: #fff; border: 4px solid #08131f; box-shadow: 0 0 0 2px #fff, 0 0 18px var(--z); transition: left 1s; }
.name { display: flex; align-items: center; gap: 2px; font-size: 15px; color: var(--ink-2); }
.name b { color: var(--z); font-weight: 600; }
.zrow { display: block; margin-bottom: 6px; }
.zrow:last-child { margin-bottom: 0; }
dl { margin: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
dt { font-size: 13px; color: var(--ink-2); }
dd { margin: 0; font-size: 28px; font-weight: 500; line-height: 1.15; }
small { display: block; color: var(--ink-3); font-size: 12px; line-height: 1.3; }
.chart { flex: 1; display: flex; flex-direction: column; gap: 4px; }
.chart i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin: 0 2px; }
</style>
