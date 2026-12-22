<script setup>
// Hélice de toutes les sorties ; le compteur suit l'apparition (ou le voyage) le long du temps.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { day, daysBetween, duration, num, plural } from '../lib/format'
import { go } from '../lib/router'
import { TERRAIN, helixScene } from '../scenes/helix'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ data: Object })
const span = computed(() => Math.max(1, daysBetween(props.data.totals.since, props.data.today)))
const runs = computed(() => {
  let [km, up, min] = [0, 0, 0]
  return props.data.runs.map((r) => ({ ...r, t: r.day / span.value, sumKm: (km += r.km), sumUp: (up += r.d_plus ?? 0), sumMin: (min += r.minutes ?? 0) }))
})
const races = computed(() => runs.value.filter((r) => r.race))
const dates = computed(() => {
  const out = []
  for (let y = +props.data.totals.since.slice(0, 4); y <= +props.data.today.slice(0, 4); y++) {
    for (const [m, label] of [['01', `janv. ${y}`], ['07', `juil. ${y}`]]) {
      const t = daysBetween(props.data.totals.since, `${y}-${m}-01`) / span.value
      if (t > 0.02 && t < 0.97) out.push({ t, label })
    }
  }
  return out
})

const stageEl = ref(null)
const flagEls = ref([])
const dateEls = ref([])
const total = reactive({ km: 0, up: 0, min: 0, n: 0 })
const picked = ref(null)
const riding = ref(false)
const shown = computed(() => (picked.value != null ? runs.value[picked.value] : null))

let scene = null
let cursor = 0
function reveal(t) {
  const list = runs.value
  if (cursor && list[cursor - 1]?.t > t) cursor = 0
  while (cursor < list.length && list[cursor].t <= t) cursor++
  const [a, b] = [list[cursor - 1], list[cursor]]
  const k = a && b && b.t > a.t ? Math.min(1, (t - a.t) / (b.t - a.t)) : 0 // le compteur glisse d'une sortie à l'autre
  const between = (key) => (a?.[key] ?? 0) + ((b?.[key] ?? a?.[key] ?? 0) - (a?.[key] ?? 0)) * (cursor < list.length ? k : 0)
  // à l'arrivée, les totaux exacts remplacent la somme des valeurs arrondies de chaque sortie
  if (cursor === list.length) Object.assign(total, { km: props.data.totals.km, up: props.data.totals.d_plus, min: props.data.totals.hours * 60, n: cursor })
  else Object.assign(total, { km: between('sumKm'), up: between('sumUp'), min: between('sumMin'), n: cursor })
  if (riding.value && a) picked.value = cursor - 1
}
onMounted(() => {
  scene = helixScene(stageEl.value, { runs: runs.value, accent: '#a488ff', accent2: '#35d7ff', onReveal: reveal, onPick: (i) => { if (!riding.value) picked.value = i ?? picked.value } })
  scene.flag(flagEls.value)
  scene.dates(dates.value.map((d, i) => ({ node: dateEls.value[i], t: d.t })))
  scene.grow()
})
onBeforeUnmount(() => scene?.dispose())

function relive() {
  if (riding.value) { riding.value = false; scene.skip(); return }
  riding.value = true
  scene.ride(17000, () => (riding.value = false))
}
const open = () => { if (!riding.value && scene?.picked != null) go(`missions/${runs.value[scene.picked].id}`) }
</script>

<template>
  <section class="hero" :class="{ riding }" aria-label="Toutes tes sorties depuis le début">
    <div ref="stageEl" class="stage" @click="open">
      <span v-for="(d, i) in dates" :key="d.label" ref="dateEls" class="date small" :class="{ mid: d.label.startsWith('juil') }" :style="{ zIndex: i }">{{ d.label }}</span>
      <span v-for="r in races" :key="r.id" ref="flagEls" class="flag"><b>{{ r.name }}</b><small class="num">{{ num(r.km, 1) }} km</small></span>
    </div>

    <div class="total">
      <span class="eyebrow">Distance totale <InfoTip label="Lire l'hélice">Chaque barreau est une sortie, placée à sa date. Plus il dépasse des brins, plus la sortie est longue. Survole un barreau pour voir la sortie, clique pour la revivre en relief.</InfoTip></span>
      <strong class="grad num">{{ num(total.km) }}<small>km</small></strong>
      <p class="num"><b>{{ num(total.n) }}</b> sorties · <b>{{ num(total.up) }}</b> m D+ · <b>{{ num(total.min / 60) }}</b> h d'effort</p>
      <p class="small faint">depuis le {{ day(data.totals.since) }} · l'équivalent de {{ plural(Math.floor(total.km / 42.195), 'marathon') }}</p>
    </div>

    <Transition name="card">
      <a v-if="shown" class="card" :href="`#/missions/${shown.id}`">
        <span class="small faint">{{ day(shown.date) }} · sortie n° {{ picked + 1 }}</span>
        <b>{{ shown.name }}</b>
        <span class="num">{{ num(shown.km, 1) }} km · {{ num(shown.d_plus) }} m D+ · {{ duration(shown.minutes * 60) }}<template v-if="shown.hr"> · FC {{ shown.hr }}</template></span>
        <span class="small faint">{{ num(shown.sumKm) }} km au compteur ce jour-là</span>
      </a>
    </Transition>

    <div class="foot">
      <ul class="small">
        <li><i :style="{ '--c': TERRAIN.plat }" />Plat</li><li><i :style="{ '--c': TERRAIN.vallonné }" />Vallonné</li><li><i :style="{ '--c': TERRAIN.montagne }" />Montagne</li><li><i style="--c: #ffe9a8" />Course</li>
      </ul>
      <button type="button" class="btn" @click="relive"><Icon :name="riding ? 'stop' : 'play'" :size="17" />{{ riding ? 'Revenir au présent' : 'Revivre l\'aventure' }}</button>
    </div>
  </section>
</template>

<style scoped>
.hero { grid-column: 1 / -1; position: relative; height: clamp(500px, 66vh, 860px); margin: -8px -10px 0; overflow-x: clip; } /* les dates au bord de la spirale ne débordent pas de la page */
.stage { position: absolute; inset: 0; }
.stage :deep(canvas) { mask-image: linear-gradient(90deg, transparent, #000 12% 92%, transparent), linear-gradient(transparent 3%, #000 30% 72%, transparent 97%); mask-composite: intersect; }
.date, .flag { position: absolute; left: 0; top: 0; white-space: nowrap; pointer-events: none; }
.date { color: var(--ink-3); }
.flag { display: flex; flex-direction: column; align-items: center; line-height: 1.2; text-shadow: 0 1px 8px #000, 0 0 3px #000; opacity: 0; transition: opacity 0.6s; }
.flag b { font-weight: 500; font-size: 13px; color: #ffe9a8; }
.flag small { color: var(--ink-2); font-size: 12px; }
.total { position: absolute; left: 10px; top: 0; pointer-events: none; isolation: isolate; }
.total::before { content: ''; position: absolute; inset: -50px -110px -70px -60px; z-index: -1; background: radial-gradient(closest-side, rgba(4, 8, 15, 0.94), rgba(4, 8, 15, 0.7) 55%, transparent); opacity: 0; transition: opacity 0.8s; } .riding .total::before { opacity: 1; }
.total .eyebrow { display: flex; align-items: center; gap: 4px; pointer-events: auto; }
.total strong { display: block; font-size: clamp(64px, 7.4vw, 128px); line-height: 0.95; font-weight: 600; font-stretch: 100%; letter-spacing: -0.02em; }
.total small { font-size: 0.3em; margin-left: 0.25em; font-weight: 500; letter-spacing: 0; }
.total p { color: var(--ink-2); margin-top: 4px; }
.total p b { color: var(--ink); font-weight: 500; }
.card { position: absolute; right: 10px; top: 0; display: flex; flex-direction: column; gap: 3px; padding: 14px 18px; border-radius: 16px; border: 1px solid var(--line-2); background: rgba(8, 17, 30, 0.78); backdrop-filter: blur(8px); text-decoration: none; max-width: min(340px, 60%); box-shadow: 0 0 40px -18px var(--accent); }
.card:hover { border-color: var(--accent); }
.card b { font-weight: 500; font-size: 17px; line-height: 1.25; }
.card-enter-active, .card-leave-active { transition: opacity 0.25s, transform 0.25s; }
.card-enter-from, .card-leave-to { opacity: 0; transform: translateY(-8px); }
.foot { position: absolute; left: 10px; right: 10px; bottom: 4px; display: flex; justify-content: space-between; align-items: flex-end; gap: 14px; flex-wrap: wrap; pointer-events: none; }
.foot > * { pointer-events: auto; }
ul { list-style: none; margin: 0; padding: 0; display: flex; gap: 16px; flex-wrap: wrap; color: var(--ink-2); }
i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 7px; background: var(--c); box-shadow: 0 0 10px var(--c); }
@media (max-width: 860px) {
  .hero { margin: 0; height: 560px; } .mid { display: none; }
  .total, .foot { left: 0; } .card, .foot { right: 0; }
  .card { top: auto; bottom: 64px; left: 0; max-width: none; }
  .flag small { display: none; } .flag b { font-size: 11px; max-width: 110px; overflow: hidden; text-overflow: ellipsis; }
}
</style>
