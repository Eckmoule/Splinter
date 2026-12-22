<script setup>
// Toutes les sorties sur une carte : chaleur des passages, pente, cœur, cases conquises ; l'histoire se rejoue.
import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { SLOPE, THERMAL, gradient } from '../lib/colors'
import { day, dayCompact, daysBetween, num, plural } from '../lib/format'
import { clamp, damp, ease, still, tween } from '../lib/motion'
import { go } from '../lib/router'
import { EXAGGERATION, bounds, colorAltitudes, createMap, visibleAltitudes } from '../map/engine'
import { ALTITUDE } from '../map/style'
import { createTraces } from '../map/traces'
import CountUp from '../ui/CountUp.vue'
import Icon from '../ui/Icon.vue'
import Segmented from '../ui/Segmented.vue'
import { buildTerritory } from './build'

const props = defineProps({ data: Object })
const runs = props.data.runs
const N = runs.length
const others = runs.filter((r) => !r.run).length
const HOT = ['#4a3bf0', '#a03cff', '#f0328c', '#ff8a2e', '#ffe45c', '#ffffff']
const MODES = {
  heat: { label: 'Chaleur', select: [1, 0, 0, 0], stops: HOT, swell: 1, width: 1.5, legend: ['1 passage'] },
  slope: { label: 'Dénivelé', select: [0, 1, 0, 0], stops: SLOPE, swell: 0, width: 2.5, legend: ['descente −20 %', 'montée +20 %'] },
  hr: { label: 'Cœur', select: [0, 0, 1, 0], stops: THERMAL, swell: 0, width: 2.5, legend: ['105 bpm', '180 bpm'] },
  cells: { label: 'Conquête', select: [1, 0, 0, 0], stops: HOT, swell: 0.4, width: 1.5, legend: ['1 visite', `${props.data.cells.max_visits} visites`] },
}
const mode = ref('heat')
const altitude = ref(false)
const year = ref('')
const years = [{ id: '', label: 'Tout' }, ...[...new Set(runs.map((r) => r.date.slice(0, 4)))].map((y) => ({ id: y, label: y }))]
const now = ref(N + 12) // instant affiché, en nombre de sorties (fractionnaire) ; au-delà de N, tout est là
const playing = ref(false)
const spot = shallowRef(null) // ce qu'il y a sous le curseur
const pinned = ref(false)
const mapEl = ref(null)
const world = shallowRef(null)
let map = null
let traces = null
let raf = 0
const eased = reactive({ columns: 0 })

const legend = computed(() => { const m = MODES[mode.value]; return { css: altitude.value && m.stops === HOT ? gradient(['#8fe6ff', '#ffffff']) : gradient(m.stops), low: m.legend[0], high: m.legend[1] ?? `${world.value?.hottest ?? ''} passages` } })
const index = computed(() => clamp(Math.floor(now.value), 0, N - 1))
const date = computed(() => runs[index.value].date)
/** Première et dernière sortie de l'année choisie (toutes par défaut). */
const range = computed(() => [runs.findIndex((r) => r.date.startsWith(year.value)), runs.findLastIndex((r) => r.date.startsWith(year.value))])
const covered = computed(() => runs.slice(range.value[0], Math.min(index.value, range.value[1]) + 1)) // ce que la carte montre à cet instant
const conquered = computed(() => {
  if (!world.value) return props.data.cells.total
  const [lo, hi] = range.value
  return Math.max(0, world.value.conquered(Math.min(index.value, hi)) - world.value.conquered(lo - 1))
})
const places = computed(() => {
  const [lo, hi] = range.value
  const count = (p) => runs.reduce((n, r, i) => n + (r.place === p.name && i >= lo && i <= hi), 0)
  return props.data.places.map((p) => ({ ...p, n: count(p) })).filter((p) => p.n).sort((a, b) => b.n - a.n).slice(0, 6)
})
/** Jour des compteurs : aujourd'hui quand tout est affiché, ou la fin de l'année choisie. */
const until = computed(() => (now.value < N ? date.value : year.value && !props.data.today.startsWith(year.value) ? `${year.value}-12-31` : props.data.today))
/** Surface d'une case au sol, en km². */
const cellArea = computed(() => ((40075 / 2 ** props.data.cells.zoom) * Math.cos((runs.at(-1).line[0][1] * Math.PI) / 180)) ** 2)

// --- frise : surface conquise au fil du temps
const first = runs[0].date
const span = Math.max(1, daysBetween(first, props.data.today))
const when = runs.map((r) => daysBetween(first, r.date) / span)
const W = 1000
const H = 56
const path = computed(() => {
  if (!world.value) return null
  const pts = when.map((t, i) => `${(t * W).toFixed(1)} ${(H - 3 - (world.value.conquered(i) / props.data.cells.total) * (H - 8)).toFixed(1)}`)
  return { line: `M0 ${H - 3}L${pts.join('L')}L${W} 5`, fill: `M0 ${H}L${pts.join('L')}L${W} 5L${W} ${H}Z` }
})
const at = computed(() => { if (now.value >= N) return 1; const i = index.value; return when[i] + ((when[i + 1] ?? 1) - when[i]) * (now.value - i) })
/** Position sur la frise (0-1) -> nombre de sorties. */
function indexOf(t) {
  if (t >= 0.999) return N + 12
  let i = when.findLastIndex((w) => w <= t)
  if (i < 0) i = 0
  return i + clamp((t - when[i]) / Math.max(1e-6, (when[i + 1] ?? 1) - when[i]), 0, 0.999)
}
let stop = () => {}
function halt() { stop(); playing.value = false }
function play() {
  halt()
  playing.value = true
  const [start, end] = year.value ? range.value.map((i) => when[i]) : [0, 1]
  const from = at.value < start || at.value >= end - 0.005 ? start : at.value
  stop = tween(34000 * (end - from), (t) => (now.value = indexOf(from + (end - from) * t)), {
    easing: (t) => t, onEnd: () => { tween(1600, (t) => (now.value = N + 12 * t)); playing.value = false },
  })
}
const toggle = () => (playing.value ? halt() : play())
function scrub(e) { halt(); now.value = indexOf(+e.target.value) }

// --- caméra
const padding = () => (mapEl.value.clientWidth > 1000 ? { top: 90, bottom: 160, left: 310, right: 300 } : { top: 40, bottom: 40, left: 20, right: 20 })
function frameTo(box, { pitch = 46, bearing = -14, duration = 2600, max = 14 } = {}) {
  const camera = map.cameraForBounds(box, { padding: padding(), maxZoom: max })
  if (!camera) return
  const to = { center: camera.center, zoom: camera.zoom, pitch, bearing }
  if (still.value) map.jumpTo(to)
  else map.flyTo({ ...to, duration, curve: 1.35 })
}
const home = props.data.places[0]
/** Vue de loin, les tracés deviennent des points : une balise par lieu les remplace. */
function beacons() {
  const features = props.data.places.map((p, i) => ({ type: 'Feature', properties: { i, name: p.name, n: p.count, label: `${p.name}\n${plural(p.count, 'sortie')}` }, geometry: { type: 'Point', coordinates: [(p.bbox[0] + p.bbox[2]) / 2, (p.bbox[1] + p.bbox[3]) / 2] } }))
  map.addSource('places', { type: 'geojson', data: { type: 'FeatureCollection', features } })
  const fade = (v) => ['interpolate', ['linear'], ['zoom'], 8.4, v, 9.6, 0]
  const size = (k) => ['*', k, ['+', 1, ['log10', ['get', 'n']]]]
  const common = { type: 'circle', source: 'places', maxzoom: 9.6 }
  map.addLayer({ id: 'beacon-halo', ...common, paint: { 'circle-radius': size(17), 'circle-blur': 1, 'circle-color': '#ff6a5c', 'circle-opacity': fade(0.75) } })
  map.addLayer({ id: 'beacon', ...common, paint: { 'circle-radius': size(3), 'circle-color': '#ffe9c2', 'circle-opacity': fade(1), 'circle-stroke-width': 1.5, 'circle-stroke-color': '#ff8a3c', 'circle-stroke-opacity': fade(1) } })
  map.addLayer({ id: 'beacon-name', type: 'symbol', source: 'places', maxzoom: 9.6, layout: { 'text-field': ['get', 'label'], 'text-font': ['Noto Sans Bold'], 'text-size': 12, 'text-variable-anchor': ['left', 'right', 'top', 'bottom'], 'text-radial-offset': 1.1, 'text-justify': 'auto', 'symbol-sort-key': ['-', ['get', 'n']] }, paint: { 'text-color': '#ffd9a0', 'text-halo-color': 'rgba(4,8,15,.9)', 'text-halo-width': 1.6, 'text-opacity': fade(1) } })
  for (const id of ['beacon-halo', 'beacon-name']) {
    map.on('click', id, (e) => { const p = props.data.places[e.features[0].properties.i]; frameTo(p === home ? core() : p.bbox) })
    map.on('mouseenter', id, () => (map.getCanvas().style.cursor = 'pointer'))
    map.on('mouseleave', id, () => (map.getCanvas().style.cursor = ''))
  }
}
/** Cœur du terrain de jeu : la zone où tu passes le plus, sans les sorties lointaines. */
function core() {
  const points = runs.filter((r) => r.place === home.name).flatMap((r) => r.line.filter((_, i) => i % 6 === 0))
  const cut = (k) => { const v = points.map((p) => p[k]).sort((a, b) => a - b); return [v[Math.floor(v.length * 0.02)], v[Math.floor(v.length * 0.98)]] }
  const [[w, e], [s, n]] = [cut(0), cut(1)]
  return [w, s, e, n]
}
const everywhere = bounds(runs.flatMap((r) => [[r.bbox[0], r.bbox[1]], [r.bbox[2], r.bbox[3]]]))

onMounted(() => {
  world.value = buildTerritory(runs, props.data.cells)
  traces = createTraces(world.value, { exaggeration: EXAGGERATION })
  map = createMap(mapEl.value, { style: { quiet: true }, bounds: everywhere, fitBoundsOptions: { padding: 60 } })
  map.on('style.load', () => { map.addLayer(traces.layer); beacons(); paint(); frameTo(core(), { duration: 5200 }) })
  map.on('mousemove', (e) => { if (!pinned.value && !playing.value) look(e) })
  map.on('mouseout', () => { if (!pinned.value) spot.value = null })
  map.on('click', (e) => { look(e); pinned.value = !!spot.value })
  map.on('idle', () => { if (altitude.value) tint() })
  map.on('movestart', () => { pinned.value = false; spot.value = null })
  let last = performance.now()
  const loop = (t) => {
    raf = requestAnimationFrame(loop)
    const dt = Math.min(0.05, (t - last) / 1000)
    last = t
    const want = mode.value === 'cells' ? 1 : 0
    if (Math.abs(eased.columns - want) < 0.002) { if (eased.columns !== want) { eased.columns = want; sync() } return }
    eased.columns = still.value ? want : damp(eased.columns, want, 3.4, dt)
    sync()
  }
  raf = requestAnimationFrame(loop)
  // premiers instants : l'histoire se dessine toute seule
  now.value = 0
  if (still.value) now.value = N + 12
  else stop = tween(6500, (t) => (now.value = t * (N + 12)), { delay: 1500, easing: ease.inOut })
})
onBeforeUnmount(() => { halt(); cancelAnimationFrame(raf); map?.remove() })

function sync() {
  if (!traces) return
  traces.state.columns = eased.columns
  traces.state.lines = 1 - 0.62 * eased.columns
  traces.state.now = now.value
  traces.repaint()
}
function paint() {
  const m = MODES[mode.value]
  Object.assign(traces.state, { select: m.select, swell: m.swell, width: m.width })
  traces.state.casing = altitude.value ? 1 : 0
  traces.colors({ line: altitude.value && m.stops === HOT ? ['#8fe6ff', '#ffffff'] : m.stops, box: HOT }) // sur un relief coloré, la chaleur se lit à l'épaisseur
  sync()
}
watch(now, sync)
watch(mode, (m) => { paint(); if (!map.isMoving()) map.easeTo({ pitch: m === 'cells' ? 60 : 46, duration: still.value ? 0 : 1200 }) })
/** Couleurs étalées sur les altitudes de la zone regardée : recalculées quand elle change vraiment. */
const tinted = shallowRef(null)
function tint() {
  paint()
  if (!altitude.value) { tinted.value = null; colorAltitudes(map, null); return }
  const range = visibleAltitudes(map)
  const was = tinted.value
  if (!range || (was && Math.abs(range[0] - was[0]) + Math.abs(range[1] - was[1]) < 0.15 * (was[1] - was[0]))) return
  tinted.value = range
  colorAltitudes(map, range)
}
watch(altitude, tint)
watch(range, (r) => { traces.state.range = r; sync() })

function look({ lngLat, point }) {
  if (map.getZoom() < 9.6) { spot.value = null; return } // de loin, ce sont les balises qui parlent
  const [lo, hi] = traces.state.range
  const found = world.value.near(lngLat.lng, lngLat.lat).filter((i) => i <= now.value && i >= lo && i <= hi)
  if (!found.length) { spot.value = null; traces.state.pick = -1; traces.repaint(); return }
  spot.value = { x: point.x, y: point.y, count: found.length, first: runs[found[0]], last: found.slice(-4).reverse().map((i) => runs[i]), flip: point.x > mapEl.value.clientWidth - 330, up: point.y > mapEl.value.clientHeight - 320 }
}
watch(spot, (s) => { if (!s && traces) { traces.state.pick = -1; traces.repaint() } })
function highlight(r) { traces.state.pick = r ? runs.indexOf(r) : -1; traces.repaint() }
defineExpose({ visit: (box) => { halt(); now.value = N + 12; window.scrollTo({ top: 0, behavior: 'smooth' }); frameTo(box) } })
</script>

<template>
  <section class="hero" aria-label="Carte de toutes tes sorties">
    <div class="view"><div ref="mapEl" class="map" /><div class="shade" /></div>

    <div class="info">
      <p class="eyebrow">Territoire conquis{{ year ? ` en ${year}` : '' }}</p>
      <p class="huge num"><CountUp :value="conquered * cellArea" :ms="playing ? 0 : 700" /><small>km²</small></p>
      <p class="muted"><b class="num">{{ num(conquered) }}</b> cases de 200 m explorées</p>
      <dl class="num">
        <div><dt>Au</dt><dd>{{ dayCompact(until) }}</dd></div>
        <div><dt>Sorties</dt><dd>{{ num(covered.length) }}</dd></div>
        <div><dt>Distance</dt><dd>{{ num(covered.reduce((s, r) => s + r.km, 0)) }}<small>km</small></dd></div>
        <div><dt>Lieux</dt><dd>{{ num(new Set(covered.map((r) => r.place)).size) }}</dd></div>
      </dl>
    </div>

    <div class="side">
      <Segmented v-model="mode" :options="Object.entries(MODES).map(([id, m]) => ({ id, label: m.label }))" label="Ce que montre la carte" />
      <div class="legend small num"><i :style="{ background: legend.css }" /><span>{{ legend.low }}</span><span>{{ legend.high }}</span></div>
      <Segmented v-model="year" :options="years" label="Année" />
      <button type="button" class="btn" :aria-pressed="altitude" :class="{ on: altitude }" @click="altitude = !altitude"><Icon name="mont" :size="17" />Altitudes en couleurs</button>
      <div v-if="tinted" class="legend small num"><i :style="{ background: gradient(ALTITUDE) }" /><span>{{ num(tinted[0]) }} m</span><span>{{ num(tinted[1]) }} m</span></div>
      <ul class="places">
        <li v-for="p in places" :key="p.name"><button type="button" @click="frameTo(p.name === home.name ? core() : p.bbox)"><span>{{ p.name }}</span><b class="num">{{ p.n }}</b></button></li>
        <li><button type="button" @click="frameTo(everywhere, { pitch: 20, bearing: 0 })"><span>Voir tout le territoire</span><Icon name="cible" :size="16" /></button></li>
      </ul>
    </div>

    <div v-if="spot" class="spot" :class="{ pinned, flip: spot.flip, up: spot.up }" :style="{ left: `${spot.x}px`, top: `${spot.y}px` }">
      <b>{{ spot.count === 1 ? 'Un seul passage' : `${num(spot.count)} passages` }}</b>
      <span class="small muted">premier le {{ day(spot.first.date) }}</span>
      <ul v-if="pinned"><li v-for="r in spot.last" :key="r.id"><button type="button" @click="go(`missions/${r.id}`)" @pointerenter="highlight(r)" @pointerleave="highlight(null)"><span>{{ r.name }}</span><span class="small faint num">{{ dayCompact(r.date) }} · {{ num(r.km, 1) }} km</span></button></li></ul>
      <span v-else class="small faint">Clique pour voir les dernières</span>
    </div>

    <div class="scrub">
      <button type="button" class="btn primary round large" :aria-label="playing ? 'Pause' : 'Rejouer ton histoire'" :title="playing ? 'Pause' : 'Rejouer ton histoire'" @click="toggle"><Icon :name="playing ? 'pause' : 'play'" :size="20" /></button>
      <div class="track">
        <svg v-if="path" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="ter" x1="0" x2="1"><stop offset="0" stop-color="#8a2be0" /><stop offset=".55" stop-color="#ff6a5c" /><stop offset="1" stop-color="#ffc44d" /></linearGradient></defs>
          <path :d="path.fill" fill="url(#ter)" opacity=".24" /><path :d="path.line" fill="none" stroke="url(#ter)" stroke-width="2.4" vector-effect="non-scaling-stroke" />
        </svg>
        <i v-for="r in runs.filter((x) => x.race)" :key="r.id" class="race" :style="{ left: `${(daysBetween(first, r.date) / span) * 100}%` }" :title="r.name" />
        <i class="thumb" :style="{ left: `${at * 100}%` }" />
        <input type="range" min="0" max="1" step="0.001" :value="at" aria-label="Date" :aria-valuetext="day(date)" @input="scrub" />
      </div>
    </div>
    <p class="hint small faint">{{ plural(runs.filter((r) => r.run).length, 'course') }}{{ others ? ` et ${plural(others, 'randonnée')}` : '' }} superposées. Glisse pour te déplacer, clic droit pour incliner, molette après un clic pour zoomer.</p>
  </section>
</template>

<style scoped>
.hero { grid-column: 1 / -1; position: relative; height: clamp(640px, 84vh, 1140px); border-radius: 24px; overflow: hidden; border: 1px solid var(--line); background: #050b16; box-shadow: 0 40px 120px -60px var(--accent); }
.view, .map, .shade { position: absolute; inset: 0; }
.shade { pointer-events: none; background: linear-gradient(90deg, rgba(4, 8, 15, 0.9), rgba(4, 8, 15, 0.45) 15%, transparent 29%), linear-gradient(transparent 72%, rgba(4, 8, 15, 0.88) 96%), linear-gradient(270deg, rgba(4, 8, 15, 0.6), transparent 20%); }
.info { position: absolute; left: 26px; top: 24px; width: 250px; pointer-events: none; text-shadow: 0 1px 12px #000; }
.huge { font-size: clamp(58px, 5.4vw, 92px); font-weight: 600; line-height: 1; letter-spacing: -0.02em; background: linear-gradient(95deg, #ff6a5c, #ffc44d); -webkit-background-clip: text; background-clip: text; color: transparent; text-shadow: none; filter: drop-shadow(0 0 22px rgba(255, 106, 92, 0.45)); margin: 4px 0 2px; }
.huge small { font-size: 24px; margin-left: 8px; font-weight: 500; }
.muted b { color: var(--ink); font-weight: 600; }
dl { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 14px; margin: 20px 0 0; } dt { font-size: 13px; color: var(--ink-2); } dd { margin: 0; font-size: 21px; font-weight: 500; white-space: nowrap; } dd small { font-size: 13px; color: var(--ink-2); margin-left: 4px; font-weight: 400; }
.side { position: absolute; right: 20px; top: 20px; width: 316px; display: flex; flex-direction: column; align-items: flex-end; gap: 12px; }
.legend { width: 100%; display: grid; grid-template-columns: 1fr auto; gap: 4px; color: var(--ink-2); padding: 9px 12px 6px; border-radius: 12px; background: rgba(6, 13, 23, 0.9); } .legend i { grid-column: 1 / -1; height: 7px; border-radius: 7px; }
.side :deep(.seg), .side .btn { background: rgba(6, 13, 23, 0.9); } .side .btn { font-size: 13px; } .side .btn.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 30%, #07111d); }
.places { list-style: none; margin: 2px 0 0; padding: 6px; width: 230px; border-radius: 16px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.9); }
.places button { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 7px 10px; border: 0; border-radius: 10px; background: none; text-align: left; font-size: 14px; } .places button:hover { background: color-mix(in srgb, var(--accent) 20%, transparent); }
.places span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .places b { font-weight: 500; color: var(--accent-2); }
.spot { position: absolute; z-index: 4; margin: 16px; padding: 10px 13px; min-width: 190px; border-radius: 14px; border: 1px solid rgba(255, 200, 150, 0.4); background: rgba(8, 14, 24, 0.94); box-shadow: 0 18px 50px -12px #000; display: flex; flex-direction: column; pointer-events: none; }
.spot.flip { transform: translateX(calc(-100% - 32px)); } .spot.up { transform: translateY(calc(-100% - 32px)); } .spot.flip.up { transform: translate(calc(-100% - 32px), calc(-100% - 32px)); }
.spot.pinned { pointer-events: auto; min-width: 260px; } .spot b { font-weight: 600; font-size: 17px; }
.spot ul { list-style: none; margin: 8px -6px -4px; padding: 0; } .spot button { width: 100%; border: 0; background: none; text-align: left; border-radius: 9px; padding: 5px 8px; display: flex; flex-direction: column; line-height: 1.3; } .spot button:hover { background: color-mix(in srgb, var(--accent) 22%, transparent); }
.scrub { position: absolute; left: 26px; right: 26px; bottom: 34px; display: flex; align-items: center; gap: 18px; }
.large { width: 56px; height: 56px; flex: none; box-shadow: 0 0 34px -6px var(--accent); }
.track { position: relative; flex: 1; height: 56px; } .track svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.track input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize; } .track:focus-within { outline: 2px solid var(--accent); outline-offset: 4px; border-radius: 8px; }
.thumb { position: absolute; top: -5px; bottom: -5px; width: 3px; margin-left: -1.5px; border-radius: 3px; background: #fff; box-shadow: 0 0 18px 3px var(--accent); pointer-events: none; }
.race { position: absolute; bottom: -5px; width: 9px; height: 9px; margin-left: -4.5px; border-radius: 50%; background: var(--gold); box-shadow: 0 0 10px var(--gold); }
.hint { position: absolute; left: 100px; bottom: 8px; }
@media (max-width: 860px) {
  .hero { height: auto; display: flex; flex-direction: column; overflow: visible; border-radius: 20px; padding-bottom: 14px; }
  .view { position: relative; inset: auto; height: 62vh; min-height: 400px; border-radius: 20px 20px 0 0; overflow: hidden; } .shade { background: linear-gradient(transparent 85%, #050b16); }
  .scrub, .info, .side, .hint { position: static; width: auto; padding: 0 16px; } .scrub { order: 1; padding-top: 10px; } .info { order: 2; padding-top: 18px; } .side { order: 3; align-items: flex-start; padding-top: 16px; } .places { width: 100%; } .hint { display: none; }
  .large { width: 48px; height: 48px; } .huge { font-size: 58px; } dl { grid-template-columns: repeat(4, 1fr); } dd { font-size: 16px; }
}
</style>
