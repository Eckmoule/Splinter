<script setup>
// Les 14 dernières nuits sur une même échelle d'heures : phases, durée, score.
import { computed } from 'vue'
import { DAYS, cap, dayShort, duration, num, toDate } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ nights: Array })
const STAGES = { awake: ['Éveil', '#ffd56a'], rem: ['Paradoxal', '#ff6aa2'], light: ['Léger', '#6f9dff'], deep: ['Profond', '#8a5cff'] }
const LEVEL = Object.keys(STAGES)
const rows = computed(() => props.nights.map((n) => {
  const from = Math.round((n.start_local_ms - Date.parse(`${n.date}T00:00:00Z`)) / 60000)
  return { ...n, from, to: from + n.minutes }
}))
const range = computed(() => [Math.floor(Math.min(...rows.value.map((r) => r.from)) / 60) * 60, Math.ceil(Math.max(...rows.value.map((r) => r.to)) / 60) * 60])
const x = (m) => ((m - range.value[0]) / (range.value[1] - range.value[0])) * 1000
const hours = computed(() => { const out = []; for (let m = range.value[0]; m <= range.value[1]; m += 120) out.push({ m, label: `${((m / 60) % 24 + 24) % 24} h` }); return out })
const tone = (score) => (score == null ? 'faint' : score >= 80 ? 'up' : score >= 60 ? '' : 'watch')
</script>

<template>
  <HudPanel title="Tes 14 dernières nuits" subtitle="Chaque palier est une phase, du sommeil profond (en bas) à l'éveil (en haut)" :delay="80">
    <template #actions><span v-for="[k, c] in Object.values(STAGES).reverse()" :key="k" class="key small"><i :style="{ background: c }" />{{ k }}</span></template>
    <ol>
      <li v-for="(n, r) in rows" :key="n.date">
        <span class="date small"><b>{{ cap(DAYS[toDate(n.date).getDay()]) }}</b> {{ dayShort(n.date) }}</span>
        <svg viewBox="0 0 1000 32" preserveAspectRatio="none" role="img" :aria-label="`Nuit du ${dayShort(n.date)} : ${duration(n.sleep_s)}`">
          <line v-for="h in hours" :key="h.m" :x1="x(h.m)" :x2="x(h.m)" y1="0" y2="32" class="grid" vector-effect="non-scaling-stroke" />
          <rect v-for="([a, b, s], i) in n.stages" :key="i" :x="x(n.from + a)" :width="Math.max(1, x(b) - x(a))" :y="LEVEL.indexOf(s) * 8 + 0.6" height="6.8" :fill="STAGES[s][1]" :style="{ animationDelay: `${r * 40 + i * 12}ms` }" />
        </svg>
        <span class="num total">{{ duration(n.sleep_s) }}</span><span class="num score" :class="tone(n.score)" title="Score de sommeil">{{ num(n.score) }}</span>
      </li>
    </ol>
    <div class="axis small faint"><span v-for="h in hours" :key="h.m" :style="{ left: `${x(h.m) / 10}%` }">{{ h.label }}</span></div>
  </HudPanel>
</template>

<style scoped>
ol { list-style: none; margin: 0; padding: 0; flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: 5px; }
li { display: grid; grid-template-columns: 96px minmax(0, 1fr) 66px 34px; gap: 14px; align-items: center; flex: 1; } li:hover svg { background: rgba(126, 203, 255, 0.05); }
svg { width: 100%; height: 100%; min-height: 26px; max-height: 46px; display: block; border-radius: 4px; } rect { animation: rise-in 0.5s both; } @keyframes rise-in { from { opacity: 0; } } .grid { stroke: rgba(126, 203, 255, 0.1); }
.date { color: var(--ink-2); white-space: nowrap; } .date b { color: var(--ink); font-weight: 500; display: inline-block; width: 34px; } .total { text-align: right; white-space: nowrap; } .score { text-align: right; font-weight: 600; font-size: 17px; }
.axis { position: relative; height: 16px; margin: 0 128px 0 110px; } .axis span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.key { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-2); margin-left: 6px; } .key i { width: 9px; height: 9px; border-radius: 3px; }
@media (max-width: 860px) { li { grid-template-columns: 76px minmax(0, 1fr) 60px 26px; gap: 8px; } .date b { width: auto; } .axis { margin: 0 102px 0 84px; } .axis span:nth-child(even) { display: none; } }
</style>
