<script setup>
// Ce que tes données disent de toi : liens mesurés entre sommeil, stress, chaleur, entraînement.
import { computed, ref } from 'vue'
import { C, alpha, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { num } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ insights: Array })
const ICON = { sommeil_hrv: 'lune', coucher: 'temps', fond: 'evolution', sommeil_stress: 'zap', stress_nuit: 'nuit', chaleur: 'chaud', pas_sommeil: 'pas' }
const key = ref(props.insights[0]?.key)
const current = computed(() => props.insights.find((i) => i.key === key.value) ?? props.insights[0])
/** Droite moyenne : on la trace à partir des moyennes par tranche, plus parlantes qu'une équation. */
const bins = computed(() => {
  const pts = [...current.value.scatter].sort((a, b) => a[0] - b[0])
  const size = Math.max(8, Math.floor(pts.length / 8))
  const out = []
  for (let i = 0; i + size <= pts.length; i += size) {
    const part = pts.slice(i, i + size)
    out.push([part.reduce((s, p) => s + p[0], 0) / size, part.reduce((s, p) => s + p[1], 0) / size])
  }
  return out
})
const option = computed(() => {
  const [x, y] = current.value.axes
  const title = { nameTextStyle: { color: C.ink3, fontSize: 12 } }
  return {
    ...base({ grid: { left: 8, right: 20, top: 30, bottom: 26, containLabel: true } }),
    tooltip: tooltip((p) => bubble(p.seriesName === 'moyenne' ? 'Moyenne de la tranche' : 'Une mesure', row(C.mint, x, num(p.value[0], 1)) + row(C.cyan, y, num(p.value[1], 1))), { trigger: 'item' }),
    xAxis: { type: 'value', scale: true, name: x, nameLocation: 'middle', nameGap: 30, ...title, axisLabel: { color: C.ink3, formatter: (v) => num(v, 1) }, splitLine: { show: false }, axisLine: { lineStyle: { color: C.axis } }, axisTick: { show: false } },
    yAxis: yAxis((v) => num(v, 1), { scale: true, name: y, nameLocation: 'end', ...title, nameTextStyle: { color: C.ink3, fontSize: 12, align: 'left', padding: [0, 0, 0, -30] } }),
    series: [
      { name: 'mesure', type: 'scatter', data: current.value.scatter, symbolSize: 5, itemStyle: { color: alpha(C.cyan, 0.26) }, large: false },
      { name: 'moyenne', type: 'line', data: bins.value, smooth: 0.2, symbol: 'circle', symbolSize: 10, z: 5, itemStyle: { color: C.lime, shadowBlur: 14, shadowColor: C.lime }, lineStyle: { width: 3, color: C.lime, shadowBlur: 12, shadowColor: C.lime } },
    ],
  }
})
</script>

<template>
  <HudPanel title="Ce que tes données disent de toi" subtitle="Des liens mesurés sur tout ton historique, pas des généralités">
    <template #actions><InfoTip label="Méthode">Chaque lien est calculé sur toutes tes journées ou sorties (corrélation, avec un seuil de significativité). Les points sont des effets moyens : ils indiquent une tendance, pas une certitude pour un jour donné. Les barres montrent la solidité du lien.</InfoTip></template>
    <div class="wrap">
      <ul>
        <li v-for="i in insights" :key="i.key">
          <button type="button" :class="{ on: i.key === current.key }" :aria-pressed="i.key === current.key" @click="key = i.key">
            <Icon :name="ICON[i.key] ?? 'zap'" :size="22" />
            <span class="t"><span class="small muted">{{ i.title }}</span><b>{{ i.value }}</b><span class="small faint">{{ i.text }}</span></span>
            <span class="force" :title="`Solidité du lien : ${i.strength} sur 5 (${num(i.n)} mesures)`"><i v-for="k in 5" :key="k" :class="{ on: k <= i.strength }" /></span>
          </button>
        </li>
      </ul>
      <div class="plot">
        <Chart :option="option" :height="430" fill :label="current.title" />
        <p class="small faint">{{ num(current.n) }} mesures ; la courbe relie la moyenne de chaque tranche.</p>
      </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.wrap { display: grid; grid-template-columns: minmax(340px, 1fr) minmax(0, 1.25fr); gap: 24px; }
ul { list-style: none; margin: 0 0 0 -8px; padding: 0; display: flex; flex-direction: column; gap: 4px; }
button { width: 100%; display: flex; align-items: center; gap: 14px; text-align: left; padding: 10px 12px; border-radius: 14px; border: 1px solid transparent; background: none; transition: background 0.2s, border-color 0.2s; }
button:hover { background: rgba(126, 203, 255, 0.05); }
button.on { background: color-mix(in srgb, var(--accent) 11%, transparent); border-color: color-mix(in srgb, var(--accent) 45%, transparent); }
svg { color: var(--accent); flex: none; }
.t { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.35; } b { font-weight: 500; font-size: 19px; }
.force { display: flex; gap: 3px; align-items: flex-end; flex: none; }
.force i { width: 4px; height: 8px; border-radius: 2px; background: rgba(126, 203, 255, 0.16); } .force i:nth-child(2) { height: 11px; } .force i:nth-child(3) { height: 14px; } .force i:nth-child(4) { height: 17px; } .force i:nth-child(5) { height: 20px; }
.force i.on { background: var(--accent-2); box-shadow: 0 0 8px var(--accent-2); }
.plot { display: flex; flex-direction: column; min-width: 0; }
@media (max-width: 1100px) { .wrap { grid-template-columns: minmax(0, 1fr); } }
</style>
