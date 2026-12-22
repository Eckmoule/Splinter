<script setup>
// Phase d'entraînement : fond, fatigue et fraîcheur, avec leur évolution récente.
import { computed } from 'vue'
import { C, base, dateTip, glow, timeAxis, yAxis } from '../lib/charts'
import { num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ phase: Object, fitness: Array })
const ICONS = { surcharge: 'feu', recuperation: 'lune', pause: 'pause', pic: 'sommet', construction: 'evolution', reprise: 'play', decharge: 'temps', maintien: 'cible' }
const TONE = { ok: 'var(--ok)', attention: 'var(--warn)', alerte: 'var(--bad)', info: 'var(--cyan)' }
const marker = computed(() => `${Math.max(3, Math.min(97, 50 + (props.phase.tsb / 40) * 50))}%`)
const option = computed(() => ({
  ...base({ grid: { left: 0, right: 10, top: 10, bottom: 0, containLabel: true } }),
  tooltip: dateTip((v) => num(v)),
  xAxis: timeAxis(120),
  yAxis: yAxis((v) => num(v), { splitNumber: 3 }),
  series: [
    ...glow('Fond', props.fitness.map((f) => [f[0], f[1]]), C.cyan, { area: 0.28, pulse: true }),
    ...glow('Fatigue', props.fitness.map((f) => [f[0], f[2]]), C.orange, { width: 1.6 }),
  ],
}))
</script>

<template>
  <HudPanel title="Phase d'entraînement" :delay="120">
    <template #actions>
      <InfoTip label="Méthode">Fond : effort moyen de tes 42 derniers jours, ce que ton corps sait encaisser. Fatigue : effort moyen des 7 derniers jours. Fraîcheur : fond moins fatigue. L'effort de chaque séance est calculé depuis ta fréquence cardiaque.</InfoTip>
    </template>
    <div class="head" :style="{ '--tone': TONE[phase.tone] ?? 'var(--cyan)' }">
      <span class="ico"><Icon :name="ICONS[phase.key] ?? 'cible'" :size="26" /></span>
      <strong>{{ phase.label }}</strong>
    </div>
    <p class="muted">{{ phase.text }}</p>
    <div class="scale" :title="`Fraîcheur : ${signed(phase.tsb)}`">
      <i :style="{ left: marker }" />
      <span>Fatigué</span><span>Équilibré</span><span>Frais</span>
    </div>
    <dl>
      <div><dt>Fond</dt><dd class="num" style="color: var(--cyan)">{{ num(phase.ctl) }}</dd><small>{{ signed(phase.ctl - phase.ctl_28d) }} en 4 sem.</small></div>
      <div><dt>Fatigue</dt><dd class="num" style="color: var(--orange)">{{ num(phase.atl) }}</dd><small>7 derniers jours</small></div>
      <div><dt>Fraîcheur</dt><dd class="num" style="color: var(--mint)">{{ signed(phase.tsb) }}</dd><small>record de fond : {{ num(phase.peak.ctl) }}</small></div>
    </dl>
    <div class="chart">
      <span class="small faint">Fond <i style="background: var(--cyan)" /> et fatigue <i style="background: var(--orange)" /> sur 4 mois</span>
      <Chart :option="option" :height="120" fill label="Fond et fatigue des quatre derniers mois" />
    </div>
  </HudPanel>
</template>

<style scoped>
.head { display: flex; align-items: center; gap: 12px; }
strong { font-size: 30px; font-weight: 500; line-height: 1.1; }
.ico { width: 46px; height: 46px; flex: none; border-radius: 14px; display: grid; place-items: center; color: var(--tone); border: 1px solid color-mix(in srgb, var(--tone) 50%, transparent); background: color-mix(in srgb, var(--tone) 14%, transparent); box-shadow: 0 0 26px -8px var(--tone); }
.scale { position: relative; display: flex; justify-content: space-between; padding-top: 20px; font-size: 12px; color: var(--ink-3); }
.scale::before { content: ''; position: absolute; left: 0; right: 0; top: 5px; height: 6px; border-radius: 6px; background: linear-gradient(90deg, var(--bad), var(--orange) 28%, #4c7dff 50%, var(--cyan) 72%, var(--mint)); opacity: 0.85; }
.scale i { position: absolute; top: 0; width: 16px; height: 16px; margin-left: -8px; border-radius: 50%; background: #fff; border: 4px solid #08131f; box-shadow: 0 0 0 2px #fff, 0 0 18px var(--mint); transition: left 1s; }
dl { margin: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
dt { font-size: 13px; color: var(--ink-2); }
dd { margin: 0; font-size: 28px; font-weight: 500; line-height: 1.15; }
small { display: block; color: var(--ink-3); font-size: 12px; line-height: 1.3; }
.chart { flex: 1; display: flex; flex-direction: column; gap: 4px; }
.chart i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin: 0 2px; }
</style>
