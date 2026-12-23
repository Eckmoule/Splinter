<script setup>
// Machine à remonter le temps : une semaine par cran, le radar redevient celui de l'époque.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { MONTHS, cap, day, daysBetween, fixed, num } from '../lib/format'
import { ease, tween } from '../lib/motion'
import { LEVELS, tunnelScene } from '../scenes/tunnel'
import { cssRamp } from '../scenes/stage'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
import TierIcon from '../ui/TierIcon.vue'

const props = defineProps({ radar: Object, races: Array })
const slices = computed(() => props.radar.slices)
const training = computed(() => Math.round(100 * props.radar.axes.slice(0, 3).reduce((sum, a) => sum + a.weight, 0)))
const N = computed(() => slices.value.length)
const first = computed(() => slices.value[0].date)
const span = computed(() => Math.max(1, daysBetween(first.value, slices.value.at(-1).date)))
const where = (iso) => daysBetween(first.value, iso) / span.value

// `cursor` glisse en continu (le cristal s'anime d'une semaine à l'autre) ; les chiffres affichés sont ceux de la semaine la plus proche
const cursor = ref(0)
const playing = ref(false)
const week = computed(() => Math.max(0, Math.min(N.value - 1, Math.round(cursor.value))))
const here = computed(() => slices.value[week.value])
const show = (axis, v) => (axis.digits ? fixed(v, axis.digits) : num(v))
const bar = (score) => `${Math.min(100, score)}%`

// --- paliers : la semaine où chacun a été atteint pour la première fois, et celui de la semaine affichée
const tierList = computed(() => props.radar.tiers ?? [])
const tierAt = (level) => tierList.value.reduce((found, t) => (level >= t.level ? t : found), tierList.value[0])
const hereTier = computed(() => (tierList.value.length ? tierAt(here.value.level) : null))
const steps = computed(() => {
  const out = []
  for (const tier of tierList.value) {
    if (!tier.reached) break
    const t = Math.max(0, Math.min(1, where(tier.reached)))
    // la semaine affichée qui contient ce jour (le cristal avance de semaine en semaine)
    const next = slices.value.findIndex((s) => s.date >= tier.reached)
    out.push({ tier, t, i: next < 0 ? N.value - 1 : next, date: tier.reached })
  }
  // insignes au-dessus de la courbe : un rang plus haut quand le précédent est trop proche
  const last = []
  for (const s of out) {
    let row = last.findIndex((t) => s.t - t >= 0.04)
    if (row < 0) row = Math.min(last.length, 2)
    last[row] = s.t
    s.row = row
    s.curve = curveY(s.i)
  }
  return out
})

// --- courbe du niveau, qui sert de piste au curseur
const W = 1000
const H = 60
const curveY = (i) => H - 4 - ((slices.value[i]?.level ?? 0) / levelTop.value) * (H - 8)
const levelTop = computed(() => Math.max(100, ...slices.value.map((s) => s.level))) // le niveau peut dépasser 100
const area = computed(() => {
  const pts = slices.value.map((s, i) => `${((i / (N.value - 1)) * W).toFixed(1)} ${curveY(i).toFixed(1)}`)
  return { line: `M${pts.join('L')}`, fill: `M0 ${H}L${pts.join('L')}L${W} ${H}Z` }
})
const marks = computed(() => props.races.map((r) => ({ ...r, t: where(r.date) })).filter((r) => r.t >= 0 && r.t <= 1))
const months = computed(() => {
  const out = []
  let [y, m] = first.value.split('-').map(Number)
  for (;;) {
    m += 1
    if (m > 12) { m = 1; y += 1 }
    const t = where(`${y}-${String(m).padStart(2, '0')}-01`)
    if (t > 0.88) return out // au-delà, les noms des axes occupent la place
    if ((m - 1) % 3 === 0 && t > 0.02) out.push({ t, label: m === 1 ? String(y) : cap(MONTHS[m - 1]), year: m === 1 })
  }
})

const stageEl = ref(null)
const axisEls = ref([])
const dateEls = ref([])
let scene = null
let stop = () => {}
onMounted(() => {
  scene = tunnelScene(stageEl.value, { slices: slices.value, races: marks.value.map((r) => r.t) })
  scene.axes(axisEls.value)
  scene.dates(months.value.map((m, i) => ({ node: dateEls.value[i], t: m.t })))
  play(4200)
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => { stop(); scene?.dispose(); window.removeEventListener('keydown', onKey) })
watch(cursor, (c) => scene?.setCursor(c))

function play(ms = 14000) {
  stop()
  target = null
  playing.value = true
  stop = tween(ms, (t) => (cursor.value = t * (N.value - 1)), { easing: ms > 6000 ? (t) => t : ease.inOut, delay: 300, onEnd: () => (playing.value = false) })
}
function halt() { stop(); playing.value = false }
const toggle = () => (playing.value ? halt() : play())

/** Va à une semaine précise, en faisant glisser le cristal. `target` : la dernière semaine demandée (plusieurs appuis rapides s'additionnent). */
let target = null
function goTo(week) {
  const to = Math.max(0, Math.min(N.value - 1, week))
  halt()
  target = to
  const from = cursor.value
  if (Math.abs(to - from) < 0.01) return
  stop = tween(Math.min(700, 260 + 90 * Math.abs(to - from)), (t) => (cursor.value = from + (to - from) * t), { easing: ease.out })
}
const step = (delta) => goTo((target ?? week.value) + delta)
function onKey(e) {
  if (e.altKey || e.ctrlKey || e.metaKey) return
  const t = e.target
  if (t?.closest?.('input:not([type=range]), textarea, select, [contenteditable], [role=dialog]')) return
  const moves = { ArrowLeft: -1, ArrowRight: 1, PageUp: -4, PageDown: 4 }
  if (e.key in moves) step(moves[e.key])
  else if (e.key === 'Home') goTo(0)
  else if (e.key === 'End') goTo(N.value - 1)
  else return
  e.preventDefault()
}
</script>

<template>
  <section class="hero" aria-label="Évolution de ton niveau semaine après semaine">
    <div ref="stageEl" class="stage">
      <span v-for="a in radar.axes" :key="a.key" ref="axisEls" class="axis small">{{ a.label }}</span>
      <span v-for="m in months" :key="m.t" ref="dateEls" class="date small" :class="{ year: m.year }">{{ m.label }}</span>
    </div>

    <div class="head">
      <span class="eyebrow">Ton niveau <InfoTip label="Principe">Chaque tranche du cristal est ton radar d'une semaine : sur chaque axe, 0 = le niveau de tes 5 % de semaines les plus faibles et 100 = celui de tes 5 % de meilleures semaines (échelle figée). Plus le volume enfle, plus ton profil est complet. Le niveau mesure le chemin vers ton objectif long terme, à {{ radar.top }} : moyenne pondérée des huit axes, l'entraînement (endurance, volume, dénivelé) comptant pour {{ training }} %.</InfoTip></span>
      <strong class="grad num">{{ num(here.level) }}</strong>
      <p><b>{{ day(here.date) }}</b></p>
      <p v-if="hereTier" class="tierline" :style="{ '--c': hereTier.color }"><TierIcon :tier="hereTier" :size="30" /><b>{{ hereTier.name }}</b></p>
    </div>

    <ul class="axes">
      <li v-for="(a, k) in radar.axes" :key="a.key" :title="a.help">
        <span class="muted">{{ a.label }}</span><b class="num">{{ show(a, here.values[k]) }} <small>{{ a.unit }}</small></b>
        <i :class="{ over: here.scores[k] > 100 }"><u :style="{ width: bar(here.scores[k]), backgroundImage: cssRamp(LEVELS), backgroundSize: `${10000 / Math.max(1, Math.min(100, here.scores[k]))}% 100%` }" /><s :style="{ left: bar(radar.now.scores[k]) }" /></i>
      </li>
      <li class="hint small faint">Trait clair : ton niveau d'aujourd'hui</li>
    </ul>

    <div class="scrub">
      <div class="buttons">
        <button type="button" class="btn round" aria-label="Semaine précédente" title="Semaine précédente (flèche gauche)" :disabled="week === 0 && !playing" @click="step(-1)"><Icon name="prev" :size="18" /></button>
        <button type="button" class="btn round" :aria-label="playing ? 'Pause' : 'Rejouer ta progression'" :title="playing ? 'Pause' : 'Rejouer ta progression'" @click="toggle"><Icon :name="playing ? 'pause' : 'play'" :size="18" /></button>
        <button type="button" class="btn round" aria-label="Semaine suivante" title="Semaine suivante (flèche droite)" :disabled="week === N - 1 && !playing" @click="step(1)"><Icon name="next" :size="18" /></button>
      </div>
      <div class="track">
        <svg :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="lvl" x1="0" x2="1"><stop v-for="(c, i) in LEVELS" :key="c" :offset="i / (LEVELS.length - 1)" :stop-color="c" /></linearGradient></defs>
          <path :d="area.fill" fill="url(#lvl)" opacity=".16" /><path :d="area.line" fill="none" stroke="url(#lvl)" stroke-width="2" vector-effect="non-scaling-stroke" />
        </svg>
        <button v-for="s in steps" :key="s.tier.key" type="button" class="step" :class="{ ahead: s.i > week }"
          :style="{ left: `${s.t * 100}%`, '--lift': `${34 + 30 * s.row}px`, '--stem': `${34 + 30 * s.row - 13 + s.curve}px` }"
          :title="`${s.tier.name} (${s.tier.level}) : atteint le ${day(s.date)}`" :aria-label="`${s.tier.name}, atteint le ${day(s.date)}`" @click="goTo(s.i)">
          <TierIcon :tier="s.tier" :size="26" :locked="s.i > week" />
        </button>
        <a v-for="r in marks" :key="r.id" class="race" :href="`#/missions/${r.id}`" :style="{ left: `${r.t * 100}%` }" :title="`${r.name}, le ${day(r.date)}`" :aria-label="r.name" />
        <i class="thumb" :style="{ left: `${(cursor / (N - 1)) * 100}%` }" />
        <input type="range" min="0" :max="N - 1" step="1" :value="week" aria-label="Semaine" :aria-valuetext="`Semaine du ${day(here.date)}, niveau ${num(here.level)}`" @input="(e) => goTo(+e.target.value)" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.hero { grid-column: 1 / -1; position: relative; height: clamp(560px, 72vh, 900px); margin: -8px -10px 0; }
.stage { position: absolute; inset: 0 0 84px; }
.stage :deep(canvas) { mask-image: linear-gradient(90deg, transparent, #000 14% 86%, transparent), linear-gradient(transparent, #000 16% 88%, transparent); mask-composite: intersect; }
.axis, .date { position: absolute; left: 0; top: 0; white-space: nowrap; pointer-events: none; text-shadow: 0 1px 6px #000, 0 0 3px #000; }
.axis { color: #eaffd0; }
.step { position: absolute; top: calc(-1 * var(--lift)); width: 26px; height: 26px; margin-left: -13px; padding: 0; border: 0; background: none; cursor: pointer; border-radius: 50%; z-index: 3; transition: opacity 0.3s, filter 0.3s; }
.step::after { content: ''; position: absolute; left: 50%; top: 26px; width: 1px; height: calc(var(--stem) - 13px); background: linear-gradient(rgba(234, 255, 208, 0.5), rgba(234, 255, 208, 0.1)); pointer-events: none; }
.step:hover { filter: brightness(1.35); z-index: 4; }
.step.ahead { opacity: 0.6; }
.tierline { display: flex; align-items: center; gap: 8px; margin-top: 6px; }
.tierline b { color: var(--c); font-size: 17px; font-weight: 600; text-shadow: 0 0 14px color-mix(in srgb, var(--c) 45%, transparent); } .date { color: var(--ink-3); } .date.year { color: var(--ink); font-weight: 600; }
.head { position: absolute; left: 10px; top: 0; pointer-events: none; }
.head .eyebrow { display: flex; align-items: center; gap: 4px; pointer-events: auto; }
.head strong { display: block; font-size: clamp(76px, 8vw, 132px); line-height: 0.95; font-weight: 600; font-stretch: 100%; letter-spacing: -0.02em; }
.head b { font-weight: 500; font-size: 19px; }
.axes { position: absolute; right: 10px; top: 0; width: 280px; list-style: none; margin: 0; padding: 16px 18px; display: flex; flex-direction: column; gap: 11px; border-radius: var(--radius); border: 1px solid var(--line); background: rgba(7, 16, 28, 0.66); backdrop-filter: blur(8px); font-size: 14px; }
.axes li { display: grid; grid-template-columns: 1fr auto; gap: 4px 8px; }
.axes b { font-weight: 500; } .axes small { color: var(--ink-3); font-weight: 400; font-size: 12px; }
.axes i { grid-column: 1 / -1; position: relative; height: 5px; border-radius: 5px; background: rgba(126, 203, 255, 0.12); }
.axes u { display: block; height: 100%; border-radius: inherit; background-repeat: no-repeat; }
.axes i.over u { box-shadow: 0 0 10px var(--gold); }
.axes i.over::after { content: '★'; position: absolute; right: -2px; top: -15px; font-size: 11px; color: var(--gold); }
.axes s { position: absolute; top: -3px; width: 2px; height: 11px; margin-left: -1px; border-radius: 2px; background: #fff; opacity: 0.8; }
.axes .hint { display: block; }
.scrub { position: absolute; left: 10px; right: 10px; bottom: 0; display: flex; align-items: center; gap: 16px; }
.buttons { display: flex; gap: 8px; }
.buttons .btn:disabled { opacity: 0.35; cursor: default; }
.track { position: relative; flex: 1; height: 60px; }
.track svg { position: absolute; inset: 0; width: 100%; height: 100%; filter: drop-shadow(0 0 8px rgba(53, 240, 184, 0.4)); }
.track input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize; }
.track:focus-within { outline: 2px solid var(--accent); outline-offset: 4px; border-radius: 8px; }
.thumb { position: absolute; top: -4px; bottom: -4px; width: 3px; margin-left: -1.5px; border-radius: 3px; background: #f2ffe0; box-shadow: 0 0 18px 2px var(--accent); pointer-events: none; }
.race { position: absolute; bottom: -5px; width: 14px; height: 14px; margin-left: -7px; border-radius: 50%; background: var(--gold); border: 3px solid #07111d; box-shadow: 0 0 12px var(--gold); z-index: 2; }
.race:hover { transform: scale(1.35); }
@media (max-width: 1100px) { .axes { width: 230px; } }
@media (max-width: 860px) {
  .hero { height: auto; margin: 0; display: flex; flex-direction: column; gap: 12px; }
  .stage { position: relative; inset: auto; height: 360px; } .head { position: static; } .axes { position: static; width: auto; order: 3; display: grid; grid-template-columns: 1fr 1fr; gap: 12px 18px; } .axes .hint { grid-column: 1 / -1; }
  .scrub { position: static; margin-top: 100px; } .axis { font-size: 10.5px; } .date:not(.year) { display: none; }
  .axes li { font-size: 13px; gap: 4px; } .axes b { white-space: nowrap; } .axes small { font-size: 11px; }
}
</style>
