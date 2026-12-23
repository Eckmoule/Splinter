<script setup>
// Horloge du sommeil : tes nuits du coucher au lever sur deux mois, la dette de la semaine et la régularité de tes horaires.
import { computed, ref } from 'vue'
import { DAYS, MONTHS, day, duration, hour, num, toDate } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ clock: Object })
const nights = computed(() => props.clock.nights)
const pointed = ref(null)
const STEP = 10 // largeur d'une nuit dans le dessin

/** Plage d'heures affichée : de l'heure de coucher la plus tôt à l'heure de lever la plus tardive (bornée de 19 h à 13 h). */
const range = computed(() => {
  const beds = nights.value.map((n) => n.bed)
  const wakes = nights.value.map((n) => n.wake)
  return [Math.max(-300, Math.floor((Math.min(...beds) - 20) / 60) * 60), Math.min(780, Math.ceil((Math.max(...wakes) + 20) / 60) * 60)]
})
const y = (m) => ((Math.min(range.value[1], Math.max(range.value[0], m)) - range.value[0]) / (range.value[1] - range.value[0])) * 100
const hours = computed(() => {
  const out = []
  for (let m = range.value[0]; m <= range.value[1]; m += 120) out.push({ m, label: `${((m / 60) % 24 + 24) % 24} h` })
  return out
})
const months = computed(() => nights.value.map((n, i) => ({ n, i })).filter(({ n, i }) => i === 0 || toDate(n.date).getMonth() !== toDate(nights.value[i - 1].date).getMonth())
  .map(({ n, i }) => ({ x: (i / nights.value.length) * 100, label: MONTHS[toDate(n.date).getMonth()] })))
const shown = computed(() => nights.value[pointed.value ?? nights.value.length - 1])
const read = computed(() => {
  const n = shown.value
  if (!n) return ''
  return `${DAYS[toDate(n.date).getDay()]} ${day(n.date)} : couché à ${hour(n.bed)}, levé à ${hour(n.wake)} · ${duration(n.sleep_s)}${n.score != null ? ` · score ${num(n.score)}` : ''}`
})
function point(e) {
  const box = e.currentTarget.getBoundingClientRect()
  const i = Math.floor(((e.clientX - box.left) / box.width) * nights.value.length)
  pointed.value = i >= 0 && i < nights.value.length ? i : null
}
const tone = (score) => (score == null ? 0.55 : 0.4 + Math.min(1, Math.max(0, (score - 40) / 50)) * 0.6)

const jetlag = computed(() => {
  const j = props.clock.jetlag_min
  if (j == null) return null
  const a = Math.abs(j)
  return { value: a, text: a < 30 ? 'Tes nuits restent calées, même le week-end.' : a < 60 ? 'Un petit décalage horaire chaque lundi.' : 'Plus d’une heure : ton corps change de fuseau chaque week-end.', later: j > 0 }
})
const regular = computed(() => {
  const { regular: now, regular_before: before } = props.clock
  return now && ['bed', 'wake'].map((side) => ({
    side, label: side === 'bed' ? 'Heure de coucher' : 'Heure de lever', value: now[side],
    text: `${now[side] < 30 ? 'très régulière' : now[side] < 60 ? 'assez régulière' : 'irrégulière'}${before ? `, d'habitude ±\u00a0${before[side]}\u00a0min` : ''}`,
  }))
})
const debt = computed(() => {
  const { debt_s: owed, debt_by_night: nights } = props.clock
  const top = Math.max(3600, ...nights.map((b) => Math.abs(b[1] ?? 0)))
  return { owed, tone: owed == null ? '' : owed >= 7 * 3600 ? 'down' : owed >= 5 * 3600 ? 'watch' : owed <= 0 ? 'up' : '',
    bars: nights.map(([date, gap]) => ({ date, gap, h: (Math.abs(gap ?? 0) / top) * 50 })) }
})
</script>

<template>
  <HudPanel title="Horloge du sommeil" subtitle="Tes deux derniers mois de nuits, du coucher (en haut) au lever (en bas)" :delay="60">
    <template #actions>
      <span class="key small"><i class="wk" />semaine</span><span class="key small"><i class="we" />week-end</span>
    </template>
    <div class="grid">
    <div>
    <div class="chart">
      <div class="hours small faint" aria-hidden="true"><span v-for="h in hours" :key="h.m" :style="{ top: `${y(h.m)}%` }">{{ h.label }}</span></div>
      <svg :viewBox="`0 0 ${nights.length * STEP} 100`" preserveAspectRatio="none" role="img" :aria-label="`Horaires de sommeil des ${nights.length} dernières nuits`" @pointermove="point" @pointerleave="pointed = null">
        <line v-for="h in hours" :key="h.m" x1="0" :x2="nights.length * STEP" :y1="y(h.m)" :y2="y(h.m)" class="grid" vector-effect="non-scaling-stroke" />
        <line v-if="clock.week" x1="0" :x2="nights.length * STEP" :y1="y(clock.week.bed)" :y2="y(clock.week.bed)" class="avg wk" vector-effect="non-scaling-stroke" />
        <line v-if="clock.week" x1="0" :x2="nights.length * STEP" :y1="y(clock.week.wake)" :y2="y(clock.week.wake)" class="avg wk" vector-effect="non-scaling-stroke" />
        <line v-if="clock.weekend" x1="0" :x2="nights.length * STEP" :y1="y(clock.weekend.bed)" :y2="y(clock.weekend.bed)" class="avg we" vector-effect="non-scaling-stroke" />
        <line v-if="clock.weekend" x1="0" :x2="nights.length * STEP" :y1="y(clock.weekend.wake)" :y2="y(clock.weekend.wake)" class="avg we" vector-effect="non-scaling-stroke" />
        <rect v-for="(n, i) in nights" :key="n.date" :x="i * STEP + 1.6" :width="STEP - 3.2" :y="y(n.bed)" :height="Math.max(0.8, y(n.wake) - y(n.bed))" rx="2.5"
          :class="['night', n.weekend ? 'we' : 'wk', { on: i === pointed }]" :style="{ opacity: tone(n.score), animationDelay: `${i * 14}ms` }" />
      </svg>
      <div class="months small faint" aria-hidden="true"><span v-for="m in months" :key="m.x" :style="{ left: `${m.x}%` }">{{ m.label }}</span></div>
    </div>
    <p class="small muted num read">{{ read }}</p>
    </div>
    <div>
    <ul class="facts">
      <li v-if="clock.week"><span class="small muted">En semaine</span><b class="num">{{ hour(clock.week.bed) }} → {{ hour(clock.week.wake) }}</b><small class="faint">{{ duration(clock.week.sleep_s) }} de sommeil en moyenne</small></li>
      <li v-if="clock.weekend"><span class="small muted">Le week-end</span><b class="num">{{ hour(clock.weekend.bed) }} → {{ hour(clock.weekend.wake) }}</b><small class="faint">{{ duration(clock.weekend.sleep_s) }} de sommeil en moyenne</small></li>
      <li v-for="r in regular ?? []" :key="r.side"><span class="small muted">{{ r.label }} <InfoTip v-if="r.side === 'bed'" label="La régularité">De combien tes heures de coucher (ou de lever) varient autour de leur moyenne, sur les {{ clock.regular_nights }} dernières nuits. Sous 30 min, ton horloge interne est calée ; au-delà d'une heure, elle a du mal à suivre.</InfoTip></span><b class="num" :class="r.value >= 60 ? 'watch' : ''">± {{ r.value }} min</b><small class="faint">{{ r.text }}</small></li>
      <li v-if="jetlag" class="wide"><span class="small muted">Décalage du week-end <InfoTip label="Le décalage du week-end">L'écart entre le milieu de tes nuits du week-end et celui de tes nuits de semaine (sur deux mois). On l'appelle aussi « jet lag social » : sous une heure, ton horloge interne suit sans peine.</InfoTip></span><b class="num" :class="jetlag.value >= 60 ? 'watch' : ''">{{ jetlag.value }} min</b><small class="faint">{{ jetlag.text }}</small></li>
    </ul>
    <div class="debt">
      <div>
        <span class="small muted">{{ debt.owed < 0 ? 'Avance' : 'Dette' }} de sommeil de la semaine
          <InfoTip label="La dette de sommeil">Ton besoin est estimé depuis tes meilleures nuits des trois derniers mois (score de 80 et plus) : leur durée médiane, entre 7 et 9 h ({{ duration(clock.need_s) }} pour toi). Sur les 7 dernières nuits, chaque nuit plus courte creuse la dette, chaque nuit plus longue la rembourse.</InfoTip></span>
        <b class="num" :class="debt.tone">{{ debt.owed == null ? '–' : duration(Math.abs(debt.owed)) }}</b>
        <small class="faint">{{ debt.owed == null ? 'pas assez de nuits mesurées' : `pour un besoin de ${duration(clock.need_s)} par nuit` }}</small>
      </div>
      <div class="bars" role="img" aria-label="Écart à ton besoin de sommeil, nuit par nuit">
        <span v-for="b in debt.bars" :key="b.date" :title="b.gap == null ? `${day(b.date)} : pas de mesure` : `${day(b.date)} : ${b.gap >= 0 ? '+' : '−'}${duration(Math.abs(b.gap))}`">
          <i v-if="b.gap != null" :class="b.gap >= 0 ? 'plus' : 'minus'" :style="{ height: `${Math.max(2, b.h)}%` }" /><small class="faint">{{ DAYS[toDate(b.date).getDay()].slice(0, 1).toUpperCase() }}</small>
        </span>
      </div>
    </div>
    </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.grid { display: grid; grid-template-columns: minmax(0, 1.8fr) minmax(300px, 1fr); gap: 30px; align-items: start; }
.key { display: inline-flex; align-items: center; gap: 6px; color: var(--ink-2); margin-left: 12px; }
.key i { width: 10px; height: 10px; border-radius: 3px; }
.key .wk, .night.wk { background: var(--cyan); fill: var(--cyan); } .key .we, .night.we { background: var(--violet); fill: var(--violet); }
.chart { position: relative; padding: 0 0 18px 38px; }
.chart svg { width: 100%; height: 250px; display: block; overflow: visible; cursor: crosshair; }
.hours span { position: absolute; left: 0; transform: translateY(-50%); }
.hours { position: absolute; left: 0; top: 0; bottom: 18px; width: 34px; }
.months { position: absolute; left: 38px; right: 0; bottom: 0; height: 16px; }
.months span { position: absolute; white-space: nowrap; }
.grid { stroke: rgba(126, 203, 255, 0.08); }
.avg { stroke-width: 1.2; stroke-dasharray: 5 5; opacity: 0.7; } .avg.wk { stroke: var(--cyan); } .avg.we { stroke: var(--violet); }
.night { transform-box: fill-box; transform-origin: top; animation: drop 0.7s cubic-bezier(0.2, 0.8, 0.2, 1) both; transition: opacity 0.2s; }
.night.on { opacity: 1 !important; filter: drop-shadow(0 0 4px #fff); }
:global(.still) .night { animation: none; }
@keyframes drop { from { transform: scaleY(0); } }
.read { margin: 6px 0 0; min-height: 1.4em; }
.facts { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 10px 18px; }
.facts li, .debt > div { display: flex; flex-direction: column; line-height: 1.3; min-width: 0; }
.facts .wide { grid-column: 1 / -1; }
.facts b, .debt b { font-size: 19px; font-weight: 500; }
.debt { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr); gap: 18px; align-items: center; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--line); }
.debt > .bars { display: grid; grid-template-columns: repeat(7, 1fr); height: 92px; padding-bottom: 18px; background: linear-gradient(rgba(255, 255, 255, 0.25), rgba(255, 255, 255, 0.25)) 0 37px / 100% 1px no-repeat; }
.bars span { position: relative; } .bars small { position: absolute; left: 0; right: 0; bottom: -18px; text-align: center; }
.bars i { position: absolute; left: 24%; right: 24%; } .plus { bottom: 50%; border-radius: 4px 4px 0 0; background: var(--mint); } .minus { top: 50%; border-radius: 0 0 4px 4px; background: var(--orange); }
@media (max-width: 1280px) { .grid { grid-template-columns: minmax(0, 1fr); gap: 14px; } }
@media (max-width: 860px) { .chart svg { height: 210px; } .debt { grid-template-columns: 1fr; } }
</style>
