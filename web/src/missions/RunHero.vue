<script setup>
// Carte 3D d'une sortie : mur de lumière, temps forts accrochés au tracé, survol filmé avec tableau de bord,
// sorties du même parcours rejouées en parallèle, profil synchronisé.
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { load, refreshAll, request } from '../lib/api'
import { clock, day, num, pace } from '../lib/format'
import { go } from '../lib/router'
import { runScene } from '../map/runScene'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
import Segmented from '../ui/Segmented.vue'
import ElevationProfile from './ElevationProfile.vue'
import RaceDialog from './RaceDialog.vue'
import ReplayDash from './ReplayDash.vue'
import { GHOST_COLORS, ghostAt, sample } from './ghosts'
import { METRIC_OPTIONS, scale } from './metrics'

// `run` : résumé (liste des sorties), le détail est chargé ici ; `ghosts` : sorties du même parcours à rejouer en parallèle
const props = defineProps({ run: Object, ghosts: { type: Array, default: () => [] } })
const emit = defineEmits(['detail'])
const detail = shallowRef(null)
const error = ref('')
const metric = ref('hr')
const heat = ref(false)
const cursor = ref(null)
const playing = ref(false)
const naming = ref(false)
const mapEl = ref(null)
const headEl = ref(null)
const flagEls = ref([])
const ghostEls = ref([])
let scene = null
let resumeAt = null // où reprendre la lecture après une pause

// vitesse du survol, retenue d'une visite à l'autre
const RATE_KEY = 'splinter-replay-rate'
const RATES = [{ id: 0.25, label: '×0,25' }, { id: 0.5, label: '×0,5' }, { id: 1, label: '×1' }, { id: 2, label: '×2' }]
const saved = (() => { try { return +localStorage.getItem(RATE_KEY) } catch { return 0 } })()
const rate = ref(RATES.some((r) => r.id === saved) ? saved : 0.5)
watch(rate, (r) => { scene?.rate(r); try { localStorage.setItem(RATE_KEY, String(r)) } catch { /* stockage indisponible */ } })

const track = computed(() => detail.value?.track ?? null)
const paint = computed(() => (track.value ? scale(track.value, metric.value) : null))
const loop = computed(() => { // départ et arrivée au même endroit ?
  const t = track.value
  return t && Math.hypot((t.lon[0] - t.lon.at(-1)) * 78, (t.lat[0] - t.lat.at(-1)) * 111) < 0.35
})
const flags = computed(() => !track.value ? [] : [
  { key: 'depart', label: loop.value ? 'Départ et arrivée' : 'Départ', i: 0 },
  ...(loop.value ? [] : [{ key: 'cible', label: 'Arrivée', i: track.value.t.length - 1 }]),
  ...detail.value.highlights,
])
const here = computed(() => {
  const t = track.value
  if (!t || cursor.value == null) return null
  const i = Math.round(cursor.value)
  const c = cursor.value
  return { km: sample(t.dist, c) / 1000, d: sample(t.dist, c), time: sample(t.t, c), alt: t.alt[i], hr: t.hr[i], pace: t.pace[i], grade: t.grade[i] }
})
/** Les sorties comparées, au même temps de course que toi. */
const riders = computed(() => {
  if (!here.value || !props.ghosts.length) return []
  return props.ghosts.map((g, k) => ({ id: g.id, date: g.date, color: GHOST_COLORS[k], ...ghostAt(g, track.value, here.value.time, here.value.d) }))
})
const gapText = (m) => (Math.abs(m) < 5 ? 'à ta hauteur' : `${m > 0 ? 'devant' : 'derrière'} de ${num(Math.abs(m))} m`)

/** Accroche le coureur et les drapeaux à leur point du mur ; deux drapeaux trop proches s'étagent. */
function place() {
  const spots = []
  flags.value.forEach((f, k) => {
    const node = flagEls.value[k]
    if (!node) return
    const p = playing.value ? null : scene.ribbon.screen(f.i)
    node.style.visibility = p ? 'visible' : 'hidden'
    if (p) spots.push({ node, ...p, lift: 26 })
  })
  spots.sort((a, b) => a.x - b.x)
  spots.forEach((s, k) => {
    for (const o of spots.slice(0, k)) if (Math.abs(o.x - s.x) < 150 && Math.abs(o.y - o.lift - (s.y - s.lift)) < 34) s.lift = s.y - (o.y - o.lift) + 38
    s.lift = Math.max(26, s.lift)
    s.node.style.transform = `translate(${s.x}px, ${s.y}px)`
    s.node.style.setProperty('--lift', `${s.lift}px`)
  })
  const p = cursor.value == null ? null : scene.ribbon.screen(cursor.value)
  headEl.value.style.visibility = p ? 'visible' : 'hidden'
  if (p) headEl.value.style.transform = `translate(${p.x}px, ${p.y}px)`
  riders.value.forEach((r, k) => {
    const node = ghostEls.value[k]
    if (!node) return
    const q = scene.ribbon.screen(r.i)
    node.style.visibility = q ? 'visible' : 'hidden'
    if (q) node.style.transform = `translate(${q.x}px, ${q.y}px)`
  })
  ghostEls.value.slice(riders.value.length).forEach((node) => node && (node.style.visibility = 'hidden'))
}

const padding = () => (mapEl.value.clientWidth > 1000 ? { top: 110, bottom: 250, left: 340, right: 300 } : { top: 60, bottom: 50, left: 26, right: 26 })
onMounted(() => { scene = runScene(mapEl.value, { padding, onFrame: place }); scene.metric(metric.value); scene.rate(rate.value); show() })
onBeforeUnmount(() => scene?.dispose())

let wanted = 0
async function show() {
  if (!props.run) return
  wanted = props.run.id
  error.value = ''
  halt()
  cursor.value = null
  resumeAt = null
  try {
    const d = await load(`sortie/${props.run.id}`)
    if (d.id !== wanted) return // une autre sortie a été choisie entre-temps
    const same = detail.value?.id === d.id
    detail.value = d
    emit('detail', d)
    if (!same && d.track) scene.show(d)
  } catch (e) { error.value = `Tracé indisponible (${e.message}).` }
}
watch(() => props.run, show)
watch(metric, (m) => scene.metric(m))
watch(heat, (h) => scene.heat(h))

// survoler le profil montre un point ; en le quittant, le curseur revient où la lecture s'est arrêtée
function hover(i) { if (!playing.value) cursor.value = i ?? resumeAt }
function seek(i) {
  const resume = playing.value
  cursor.value = i
  resumeAt = i
  if (resume) play(i)
}
function play(from) {
  playing.value = true
  scene.fly(from, { onStep: (i) => (cursor.value = i), onEnd: () => { playing.value = false; cursor.value = null; resumeAt = null; scene.overview() } })
}
function halt() {
  if (playing.value) resumeAt = cursor.value
  playing.value = false
  scene?.stop()
}
const toggle = () => { if (playing.value) halt(); else play(resumeAt != null && resumeAt < track.value.t.length - 2 ? resumeAt : 0) }
function overview() { halt(); resumeAt = null; cursor.value = null; scene.overview() }
function visit(h) { halt(); resumeAt = h.i; cursor.value = h.i; scene.visit(h.i) }

async function star() {
  if (!props.run.race) { naming.value = true; return }
  go(`missions/${props.run.id}`) // la sortie reste affichée : un clic suffit pour annuler
  await request(`courses/${props.run.id}`, { method: 'PUT', body: { starred: false } })
  refreshAll()
}
</script>

<template>
  <section class="hero" :class="{ playing }" :aria-label="`Carte de ${run.name}`">
    <div class="view">
      <div ref="mapEl" class="map" />
      <div class="shade" />
      <div class="overlay" aria-hidden="true">
        <span v-for="(f, k) in flags" :key="`${run.id}-${f.key}`" :ref="(n) => (flagEls[k] = n)" class="flag" :class="f.key"><b><Icon :name="f.key" :size="15" />{{ f.value ?? f.label }}</b></span>
        <span v-for="(g, k) in ghosts" :key="g.id" :ref="(n) => (ghostEls[k] = n)" class="ghost" :style="{ '--g': GHOST_COLORS[k] }"><i /></span>
        <span ref="headEl" class="runner"><i /></span>
      </div>
    </div>

    <div class="info">
      <p class="eyebrow">{{ day(run.date) }}<template v-if="run.place"> · {{ run.place }}</template></p>
      <h2>{{ run.name }}</h2>
      <div class="tools">
        <button type="button" class="btn round" :class="{ starred: run.race }" :title="run.race ? 'Retirer des courses mises en avant' : 'Mettre en avant comme course'" :aria-label="run.race ? 'Retirer des courses mises en avant' : 'Mettre en avant comme course'" :aria-pressed="run.race" @click="star"><Icon name="star" :size="17" /></button>
        <button v-if="run.race" type="button" class="btn round" title="Renommer" aria-label="Renommer" @click="naming = true"><Icon name="edit" :size="17" /></button>
        <span v-if="run.conditions" class="small muted">{{ num(run.temp_c) }} °C, {{ run.conditions }}</span>
      </div>
      <dl class="num">
        <div class="big"><dt>Distance</dt><dd>{{ num(run.km, 1) }}<small>km</small></dd></div>
        <div class="big"><dt>Dénivelé</dt><dd>{{ num(run.d_plus) }}<small>m D+</small></dd></div>
        <div><dt>Temps</dt><dd>{{ clock(run.elapsed_s) }}</dd></div>
        <div><dt>Allure</dt><dd>{{ pace(run.pace_s) }}<small>/km</small></dd></div>
        <div><dt>FC moyenne</dt><dd>{{ num(run.avg_hr) }}<small>bpm</small></dd></div>
        <div><dt>Effort</dt><dd>{{ num(run.load) }}</dd></div>
      </dl>
      <p v-if="error" class="down small">{{ error }}</p>
    </div>

    <div class="side">
      <Segmented v-model="metric" :options="METRIC_OPTIONS" label="Mesure affichée sur le tracé" />
      <div v-if="paint" class="legend small num"><i :style="{ background: paint.css }" /><span>{{ paint.low }}</span><span>{{ paint.high }}</span></div>
      <button type="button" class="btn" :aria-pressed="heat" :class="{ on: heat }" @click="heat = !heat"><Icon name="mont" :size="17" />Altitudes en couleurs</button>
      <ul v-if="riders.length" class="riders small" aria-label="Sorties rejouées en parallèle">
        <li><i class="me" /><span>Toi</span><b class="num">{{ here.hr ? `${num(here.hr)} bpm` : '' }}</b></li>
        <li v-for="r in riders" :key="r.id" :style="{ '--g': r.color }">
          <i /><span>{{ day(r.date) }}<em class="faint">{{ r.done ? 'arrivée' : gapText(r.gap) }}</em></span><b class="num">{{ r.hr ? `${num(r.hr)} bpm` : '' }}</b>
        </li>
      </ul>
      <ul v-else-if="detail?.highlights?.length" class="marks">
        <li v-for="h in detail.highlights" :key="h.key"><button type="button" @click="visit(h)"><Icon :name="h.key" :size="18" /><span><b class="num">{{ h.value }}</b><span class="small faint">{{ h.label }}</span></span></button></li>
      </ul>
    </div>

    <div class="dock">
      <div class="transport">
        <button type="button" class="btn primary round large" :disabled="!track" :aria-label="playing ? 'Pause' : 'Survoler le parcours'" :title="playing ? 'Pause' : 'Survoler le parcours'" @click="toggle"><Icon :name="playing ? 'pause' : 'play'" :size="22" /></button>
        <button type="button" class="btn small" :disabled="!track" @click="overview">Vue d'ensemble</button>
      </div>
      <div class="graph">
        <div class="bar">
          <ReplayDash v-if="here" :here="here" :total="run.km" :zones="detail?.hr_zones" />
          <p v-else class="read small faint">Survole le profil, ou lance le survol du parcours <InfoTip label="Lecture">Pendant la lecture, le tableau de bord suit ton cœur, ton allure et la pente, en couleur quand ça chauffe. La hauteur et la couleur du mur suivent la mesure choisie. Fais glisser la carte pour te déplacer, clic droit pour l'incliner, molette (après un clic) pour zoomer.</InfoTip></p>
          <div class="speed"><span class="small faint">Vitesse</span><Segmented v-model="rate" :options="RATES" label="Vitesse du survol" /></div>
        </div>
        <ElevationProfile v-if="track && paint" :track="track" :paint="paint" :cursor="cursor" :highlights="detail.highlights" :playing="playing" @hover="hover" @seek="seek" />
      </div>
    </div>
    <RaceDialog v-if="naming" :run="run" @close="naming = false" />
  </section>
</template>

<style scoped>
.hero { grid-column: 1 / -1; position: relative; height: clamp(620px, 80vh, 1080px); border-radius: 24px; overflow: hidden; border: 1px solid var(--line); background: #050b16; box-shadow: 0 40px 120px -60px var(--accent); }
.view, .map, .overlay, .shade { position: absolute; inset: 0; }
.shade { pointer-events: none; background: linear-gradient(90deg, rgba(4, 8, 15, 0.92), rgba(4, 8, 15, 0.6) 17%, transparent 32%), linear-gradient(transparent 62%, rgba(4, 8, 15, 0.9) 92%), linear-gradient(270deg, rgba(4, 8, 15, 0.6), transparent 20%); transition: opacity 0.6s; }
.playing .shade { opacity: 0.8; }
.overlay { pointer-events: none; overflow: hidden; }
.overlay > span { position: absolute; left: 0; top: 0; visibility: hidden; will-change: transform; }
.flag { --lift: 26px; width: 0; height: 0; }
.flag::before { content: ''; position: absolute; left: -0.75px; bottom: 0; width: 1.5px; height: var(--lift); background: linear-gradient(#fff, rgba(255, 255, 255, 0.25)); }
.flag b { position: absolute; bottom: var(--lift); left: 0; transform: translateX(-50%); display: flex; align-items: center; gap: 6px; white-space: nowrap; font-size: 13px; font-weight: 500; padding: 4px 10px 4px 8px; border-radius: 999px; background: rgba(6, 14, 25, 0.86); border: 1px solid rgba(255, 255, 255, 0.28); }
.flag.coeur :deep(svg) { color: var(--rose); } .flag.sommet :deep(svg) { color: var(--mint); } .flag.mur :deep(svg) { color: var(--orange); } .flag.eclair :deep(svg) { color: var(--gold); }
.runner i { position: absolute; width: 18px; height: 18px; margin: -9px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 6px rgba(255, 255, 255, 0.22), 0 0 44px 14px var(--accent); }
.runner::before { content: ''; position: absolute; left: -1px; bottom: 6px; width: 2px; height: 64px; background: linear-gradient(transparent, #fff); }
.ghost i { position: absolute; width: 13px; height: 13px; margin: -6.5px; border-radius: 50%; background: var(--g); border: 2px solid #07111d; box-shadow: 0 0 0 3px color-mix(in srgb, var(--g) 30%, transparent), 0 0 26px 6px var(--g); }
.ghost::before { content: ''; position: absolute; left: -1px; bottom: 5px; width: 2px; height: 40px; background: linear-gradient(transparent, var(--g)); opacity: 0.8; }
.riders { list-style: none; margin: 4px 0 0; padding: 10px 12px; width: 100%; display: flex; flex-direction: column; gap: 8px; border-radius: 12px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.9); }
.riders li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 9px; }
.riders i { width: 10px; height: 10px; border-radius: 50%; background: var(--g); box-shadow: 0 0 10px var(--g); }
.riders i.me { background: #fff; box-shadow: 0 0 10px var(--accent); }
.riders span { display: flex; flex-direction: column; line-height: 1.2; } .riders em { font-style: normal; font-size: 12px; }
.riders b { font-weight: 500; white-space: nowrap; }

.info { position: absolute; left: 26px; top: 24px; width: 290px; }
h2 { font-size: clamp(24px, 2vw, 34px); font-weight: 500; line-height: 1.12; margin: 6px 0 12px; text-wrap: balance; text-shadow: 0 2px 18px #000; }
.tools { display: flex; align-items: center; gap: 8px; }
.starred { color: var(--gold); border-color: var(--gold); box-shadow: 0 0 18px -6px var(--gold); } .starred :deep(svg) { fill: currentColor; }
dl { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 16px; margin: 20px 0 0; }
dt { font-size: 13px; color: var(--ink-2); } dd { margin: 0; font-size: 22px; font-weight: 500; line-height: 1.15; white-space: nowrap; text-shadow: 0 1px 12px #000; }
.big dd { font-size: 38px; } dd small { font-size: 14px; color: var(--ink-2); margin-left: 5px; font-weight: 400; }
.side { position: absolute; right: 20px; top: 20px; width: 262px; display: flex; flex-direction: column; align-items: flex-end; gap: 12px; }
.legend { width: 100%; display: grid; grid-template-columns: 1fr auto; gap: 4px; color: var(--ink-2); padding: 9px 12px 6px; border-radius: 12px; background: rgba(6, 13, 23, 0.9); } .legend i { grid-column: 1 / -1; height: 7px; border-radius: 7px; }
.btn.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 24%, transparent); }
.side :deep(.seg), .side .btn { background: rgba(6, 13, 23, 0.9); } .side .btn { font-size: 13px; } .side .btn.on { background: color-mix(in srgb, var(--accent) 30%, #07111d); }
.marks { list-style: none; margin: 4px 0 0; padding: 0; width: 100%; display: flex; flex-direction: column; gap: 6px; }
.marks button { width: 100%; display: flex; align-items: center; gap: 12px; text-align: left; padding: 8px 12px; border-radius: 12px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.9); transition: border-color 0.2s, background 0.2s; }
.marks button:hover { border-color: var(--accent); background: rgba(20, 34, 52, 0.86); }
.marks svg { color: var(--accent); flex: none; } .marks span span { display: block; line-height: 1.2; } .marks b { font-weight: 500; font-size: 16px; display: block; line-height: 1.25; }
.dock { position: absolute; left: 26px; right: 26px; bottom: 16px; height: 196px; display: flex; gap: 20px; align-items: center; }
.transport { display: flex; flex-direction: column; align-items: center; gap: 10px; flex: none; }
.large { width: 64px; height: 64px; box-shadow: 0 0 40px -6px var(--accent); }
.transport .btn.small { min-height: 30px; padding: 3px 11px; font-size: 12.5px; background: rgba(6, 14, 25, 0.78); }
.graph { flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; } .graph > :last-child { flex: 1; }
.bar { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; min-height: 64px; margin-bottom: 6px; }
.bar > :first-child { flex: 1; min-width: 0; }
.read { display: flex; align-items: center; gap: 4px; margin: 0; }
.speed { display: flex; align-items: center; gap: 10px; flex: none; }
.speed :deep(.seg) { background: rgba(6, 13, 23, 0.9); }
@media (max-width: 1280px) { .marks { display: none; } }
@media (max-width: 860px) {
  .hero { height: auto; display: flex; flex-direction: column; border-radius: 20px; overflow: visible; }
  .view { position: relative; inset: auto; height: 58vh; min-height: 380px; border-radius: 20px 20px 0 0; overflow: hidden; order: 0; }
  .shade { background: linear-gradient(transparent 80%, #050b16); }
  .info, .side, .dock { position: static; width: auto; padding: 0 16px; }
  .dock { order: 1; height: auto; padding-bottom: 6px; gap: 12px; align-items: flex-start; } .transport .small { display: none; } .large { width: 52px; height: 52px; }
  .graph { height: auto; } .graph > :last-child { height: 110px; flex: none; }
  .bar { flex-direction: column; align-items: stretch; gap: 8px; } .speed .small { display: none; }
  .info { order: 2; padding-top: 14px; } .side { order: 3; align-items: flex-start; padding: 16px; } .flag { display: none; }
  .read { white-space: normal; font-size: 12px; }
  dl { grid-template-columns: repeat(3, 1fr); } .big dd { font-size: 26px; } dd { font-size: 18px; }
}
</style>
