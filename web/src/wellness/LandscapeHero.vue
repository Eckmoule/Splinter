<script setup>
// Le relief de tes journées : chaque ligne est un jour, de minuit à minuit. On remonte le temps avec la frise.
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { DAYS, MONTHS, cap, day, daysBetween, duration, num, plural, toDate } from '../lib/format'
import { clamp, ease, tween } from '../lib/motion'
import { landscapeScene } from '../scenes/landscape'
import CountUp from '../ui/CountUp.vue'
import Icon from '../ui/Icon.vue'
import Segmented from '../ui/Segmented.vue'
import { METRICS, METRIC_OPTIONS, summary } from './day'

const props = defineProps({ health: Object, land: Object, metric: String })
defineEmits(['metric'])
const HOURS = ['minuit', '3 h', '6 h', '9 h', 'midi', '15 h', '18 h', '21 h', 'minuit']

const rows = props.land.dates.length
const bins = props.land.bins
const m = computed(() => METRICS[props.metric])
const cursor = ref(0)
const playing = ref(false)
const hover = shallowRef(null)
const row = computed(() => hover.value?.row ?? Math.round(cursor.value))
const iso = computed(() => props.land.dates[row.value])
const at = computed(() => daysBetween(props.health.start, iso.value)) // rang dans les séries quotidiennes
const sums = computed(() => props.land.dates.map((_, r) => summary(props.land, r)))
const here = computed(() => sums.value[row.value])
const main = computed(() => (props.metric === 'bb' ? 'max' : 'mean'))
const others = computed(() => ['min', 'mean', 'max'].map((k, i) => ({ k, label: m.value.words[i] })).filter((x) => x.k !== main.value))
const daily = computed(() => { const s = props.health.series; const i = at.value; return { sleep: s.sleep_s[i], steps: s.steps[i] } })
const runs = computed(() => new Map(props.health.runs.map((r) => [r[0], r])))
const run = computed(() => runs.value.get(at.value))
const title = computed(() => { const d = toDate(iso.value); return `${cap(DAYS[d.getDay()])} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}` })
const time = (bin) => `${Math.floor(bin / 4)} h ${String((bin % 4) * 15).padStart(2, '0')}`
const tip = computed(() => {
  if (!hover.value) return null
  const i = hover.value.row * bins + hover.value.bin
  return { ...hover.value, time: time(hover.value.bin), value: props.land.present[i] ? `${num(props.land.raw[i])}${m.value.unit ? ` ${m.value.unit}` : ''}` : 'pas de mesure' }
})

// --- frise : la valeur principale, jour après jour
const W = 1000
const H = 54
const path = computed(() => {
  const v = sums.value.map((s) => s?.[main.value] ?? null)
  const known = v.filter((x) => x != null)
  const [lo, hi] = [Math.min(...known), Math.max(...known)]
  const pts = v.map((x, i) => (x == null ? null : `${((i / Math.max(1, rows - 1)) * W).toFixed(1)} ${(H - 5 - ((x - lo) / Math.max(1, hi - lo)) * (H - 12)).toFixed(1)}`)).filter(Boolean)
  return { line: `M${pts.join('L')}`, fill: `M0 ${H}L${pts.join('L')}L${W} ${H}Z` }
})
const months = computed(() => {
  const out = []
  props.land.dates.forEach((d, r) => {
    if (r && d.slice(0, 7) === props.land.dates[r - 1].slice(0, 7)) return
    if (out.length && r - out.at(-1).row < rows * 0.055) return
    const [y, mo] = d.split('-').map(Number)
    out.push({ row: r, label: mo === 1 || !out.length ? `${cap(MONTHS[mo - 1])} ${y}` : cap(MONTHS[mo - 1]) })
  })
  return out
})

// --- scène
const stageEl = ref(null)
const hourEls = ref([])
const monthEls = ref([])
let scene = null
let stop = () => {}
function asleep() {
  const { bed_min: bed, wake_min: wake } = props.health.series
  const out = new Uint8Array(rows * bins)
  props.land.dates.forEach((d, r) => {
    const i = daysBetween(props.health.start, d)
    for (let b = 0; b < bins; b++) {
      const t = (b + 0.5) * 15
      const morning = bed[i] != null && t >= bed[i] && t <= wake[i]
      const evening = bed[i + 1] != null && t - 1440 >= bed[i + 1]
      if (morning || evening) out[r * bins + b] = 1
    }
  })
  return out
}
function feed() {
  const { lo, hi, stops, gamma } = m.value
  const t = Float32Array.from(props.land.filled, (v) => clamp((v - lo) / (hi - lo)))
  scene.setValues({ t, present: props.land.solid, stops, gamma })
}
function halt() { stop(); playing.value = false }
function play(ms = 9000) {
  halt()
  const from = cursor.value >= rows - 1.5 ? 0 : cursor.value
  playing.value = true
  stop = tween(ms * (1 - from / rows), (t) => (cursor.value = from + (rows - 1 - from) * t), { easing: ease.inOut, onEnd: () => (playing.value = false) })
}
onMounted(() => {
  scene = landscapeScene(stageEl.value, { rows, bins, asleep: asleep(), onHover: (h) => (hover.value = h) })
  scene.hourLabels(hourEls.value)
  scene.monthLabels(months.value.map((x, i) => ({ node: monthEls.value[i], row: x.row })))
  feed()
  play(3800)
})
onBeforeUnmount(() => { stop(); scene?.dispose() })
watch(cursor, (c) => scene?.setCursor(c))
watch(() => props.land, () => scene && feed())
</script>

<template>
  <section class="hero" aria-label="Le relief de tes journées">
    <div ref="stageEl" class="stage">
      <span v-for="(h, i) in HOURS" :key="i" :ref="(n) => (hourEls[i] = n)" class="tag" :class="{ minor: i % 2 }">{{ h }}</span>
      <span v-for="(x, i) in months" :key="x.row" :ref="(n) => (monthEls[i] = n)" class="tag side-tag">{{ x.label }}</span>
      <div v-if="tip" class="tip" :class="{ flip: tip.x > (stageEl?.clientWidth ?? 0) - 220 }" :style="{ left: `${tip.x}px`, top: `${tip.y}px` }"><b class="num">{{ tip.value }}</b><span class="small muted num">{{ title }} · {{ tip.time }}</span></div>
    </div>

    <div class="shade" />
    <div class="info">
      <p class="eyebrow">Le relief de tes journées</p>
      <h2>{{ title }}<span v-if="iso === health.today" class="small live">en cours</span></h2>
      <p v-if="here" class="huge num"><CountUp :value="here[main]" :ms="playing || hover ? 0 : 500" /><small>{{ m.unit }} {{ main === 'max' ? 'au plus haut' : 'en moyenne' }}</small></p>
      <dl class="num">
        <div v-for="o in others" :key="o.k"><dt>{{ o.label }}</dt><dd>{{ num(here?.[o.k]) }}<small>{{ m.unit }}</small></dd></div>
        <div><dt>Sommeil</dt><dd>{{ duration(daily.sleep) }}</dd></div>
        <div><dt>Pas</dt><dd>{{ num(daily.steps) }}</dd></div>
        <div v-if="run" class="run"><dt>Course</dt><dd><a :href="`#/missions/${run[4]}`">{{ num(run[1], 1) }}<small>km</small></a></dd></div>
      </dl>
    </div>

    <div class="side">
      <Segmented :model-value="metric" :options="METRIC_OPTIONS" label="Mesure affichée" @update:model-value="(v) => $emit('metric', v)" />
      <div class="legend small num"><i :style="{ background: `linear-gradient(90deg, ${m.stops.map(([p, c]) => `${c} ${p * 100}%`).join(', ')})` }" /><span>{{ m.lo }}{{ m.unit && ` ${m.unit}` }}</span><span>{{ m.hi }}{{ m.unit && ` ${m.unit}` }}</span></div>
      <p class="small muted">{{ m.note }}</p>
    </div>
    <p v-if="land.waiting" class="waiting small faint">{{ plural(land.waiting, 'journée plus ancienne attend', 'journées plus anciennes attendent') }} dans les archives de Garmin. Il en ressort une trentaine par jour : le relief s'allonge tout seul.</p>

    <div class="scrub">
      <button type="button" class="btn primary round large" :aria-label="playing ? 'Pause' : 'Rejouer les journées'" :title="playing ? 'Pause' : 'Rejouer les journées'" @click="playing ? halt() : play()"><Icon :name="playing ? 'pause' : 'play'" :size="20" /></button>
      <div class="track">
        <svg :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="relief" x1="0" x2="1"><stop offset="0" stop-color="#a488ff" /><stop offset="1" stop-color="#ff6aa2" /></linearGradient></defs>
          <path :d="path.fill" fill="url(#relief)" opacity=".2" /><path :d="path.line" fill="none" stroke="url(#relief)" stroke-width="2" vector-effect="non-scaling-stroke" />
        </svg>
        <i v-for="x in months" :key="x.row" class="month small" :style="{ left: `${(x.row / Math.max(1, rows - 1)) * 100}%` }">{{ x.label }}</i>
        <i class="thumb" :style="{ left: `${(cursor / Math.max(1, rows - 1)) * 100}%` }" />
        <input type="range" min="0" :max="rows - 1" step="1" :value="Math.round(cursor)" aria-label="Jour" :aria-valuetext="day(iso)" @input="(e) => { halt(); cursor = +e.target.value }" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.hero { grid-column: 1 / -1; position: relative; height: clamp(620px, 78vh, 1080px); border-radius: 24px; overflow: hidden; border: 1px solid var(--line); background: radial-gradient(90% 80% at 56% 100%, rgba(120, 50, 150, 0.2), transparent 70%), linear-gradient(180deg, rgba(8, 14, 30, 0.75), rgba(5, 9, 18, 0.9)); box-shadow: 0 40px 120px -60px var(--accent); }
.stage { position: absolute; inset: 0; cursor: grab; touch-action: pan-y; user-select: none; } .stage:active { cursor: grabbing; }
.shade { position: absolute; inset: 0; pointer-events: none; background: radial-gradient(420px 360px at 8% 12%, rgba(6, 10, 20, 0.86), transparent 72%), radial-gradient(360px 260px at 96% 10%, rgba(6, 10, 20, 0.7), transparent 75%); }
.tag { position: absolute; left: 0; top: 0; pointer-events: none; font-size: 13px; color: var(--ink-2); white-space: nowrap; text-shadow: 0 0 8px #000, 0 0 3px #000; transition: opacity 0.3s; } .minor { color: var(--ink-3); font-size: 12px; } .side-tag { font-size: 12.5px; margin-left: -18px; }
.tip { position: absolute; z-index: 4; margin: -62px 0 0 18px; padding: 8px 12px; border-radius: 12px; border: 1px solid rgba(255, 170, 210, 0.4); background: rgba(10, 12, 26, 0.92); pointer-events: none; display: flex; flex-direction: column; white-space: nowrap; box-shadow: 0 16px 40px -12px #000; } .tip.flip { transform: translateX(calc(-100% - 36px)); } .tip b { font-size: 18px; font-weight: 600; }
.info { position: absolute; left: 26px; top: 24px; width: 270px; pointer-events: none; text-shadow: 0 1px 12px #000; }
h2 { font-size: 26px; font-weight: 500; margin-top: 4px; white-space: nowrap; font-variant-numeric: tabular-nums; } .live { margin-left: 10px; padding: 2px 9px; border-radius: 99px; vertical-align: middle; font-size: 12px; color: var(--ok); border: 1px solid color-mix(in srgb, var(--ok) 45%, transparent); }
.huge { font-size: clamp(52px, 4.6vw, 78px); font-weight: 600; line-height: 1; letter-spacing: -0.02em; background: linear-gradient(95deg, #ff6aa2, #a488ff); -webkit-background-clip: text; background-clip: text; color: transparent; text-shadow: none; filter: drop-shadow(0 0 22px rgba(255, 106, 162, 0.4)); margin: 10px 0 2px; white-space: nowrap; }
.huge small { font-size: 17px; margin-left: 8px; font-weight: 500; letter-spacing: 0; }
dl { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 14px; margin: 18px 0 0; } dt { font-size: 13px; color: var(--ink-2); } dd { margin: 0; font-size: 21px; font-weight: 500; white-space: nowrap; } dd small { font-size: 13px; color: var(--ink-2); margin-left: 4px; font-weight: 400; } .run a { color: var(--orange); pointer-events: auto; text-underline-offset: 4px; }
.side { position: absolute; right: 20px; top: 20px; width: 290px; display: flex; flex-direction: column; align-items: flex-end; gap: 12px; text-align: right; text-shadow: 0 1px 8px #000; }
.side p { max-width: 260px; text-wrap: pretty; }
.legend { width: 100%; display: grid; grid-template-columns: 1fr auto; gap: 4px; color: var(--ink-2); text-align: left; } .legend i { grid-column: 1 / -1; height: 7px; border-radius: 7px; }
.waiting { position: absolute; right: 26px; bottom: 102px; pointer-events: none; text-shadow: 0 1px 8px #000; }
.scrub { position: absolute; left: 26px; right: 26px; bottom: 22px; display: flex; align-items: center; gap: 18px; }
.large { width: 56px; height: 56px; flex: none; box-shadow: 0 0 34px -6px var(--accent); }
.track { position: relative; flex: 1; height: 70px; } .track svg { position: absolute; left: 0; right: 0; top: 0; width: 100%; height: 52px; }
.track input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize; } .track:focus-within { outline: 2px solid var(--accent); outline-offset: 4px; border-radius: 8px; }
.thumb { position: absolute; top: -4px; height: 58px; width: 3px; margin-left: -1.5px; border-radius: 3px; background: #fff; box-shadow: 0 0 18px 3px var(--accent); pointer-events: none; }
.month { position: absolute; bottom: 0; font-style: normal; color: var(--ink-3); white-space: nowrap; font-size: 12px; }
@media (max-width: 860px) {
  .shade { display: none; }
  .hero { height: auto; display: flex; flex-direction: column; border-radius: 20px; padding-bottom: 14px; }
  .stage { position: relative; inset: auto; height: 58vh; min-height: 380px; } .minor { display: none; }
  .info, .side, .scrub, .waiting { position: static; width: auto; padding: 0 16px; } .waiting { order: 4; padding-top: 12px; } .scrub { order: 1; padding-top: 8px; } .info { order: 2; padding-top: 14px; } .side { order: 3; align-items: flex-start; text-align: left; padding-top: 16px; } .side p { max-width: none; }
  .large { width: 48px; height: 48px; } dl { grid-template-columns: repeat(3, 1fr); } dd { font-size: 17px; } .month:nth-of-type(even) { display: none; }
}
</style>
