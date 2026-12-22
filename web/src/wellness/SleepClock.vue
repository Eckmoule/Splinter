<script setup>
// L'horloge de tes jours : un cercle par journée, le premier au centre, aujourd'hui au bord. Les nuits dessinent
// un éventail, les courses des éclats orange à l'heure où tu les as courues.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { css, ramp } from '../lib/colors'
import { addDays, dayCompact, hour, num } from '../lib/format'
import { ease, onceVisible, tween } from '../lib/motion'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ health: Object })
const SCORE = ['#ff4f8b', '#8a5cff', '#4c9dff', '#35f0d0']
const [LOW, HIGH] = [50, 95]
const INNER = 0.3 // part du rayon laissée au texte
const paint = ramp(SCORE)
const n = computed(() => props.health.n)
const s = computed(() => props.health.series)
const rhythm = computed(() => props.health.rhythm)

const box = ref(null)
const canvas = ref(null)
const size = ref(0)
const grown = ref(0)
const pointed = ref(null)
const R = computed(() => size.value / 2 - 28)
const roomy = computed(() => R.value * INNER * 2 > 150) // le centre a la place d'une phrase
const radius = (i) => R.value * (INNER + (1 - INNER) * ((i + 0.5) / n.value))
const angle = (minute) => (minute / 1440) * Math.PI * 2 - Math.PI / 2

function draw() {
  const c = canvas.value
  if (!c || size.value < 50) return
  const dpr = Math.min(2, devicePixelRatio)
  if (c.width !== Math.round(size.value * dpr)) c.width = c.height = Math.round(size.value * dpr)
  const g = c.getContext('2d')
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  g.clearRect(0, 0, size.value, size.value)
  g.translate(size.value / 2, size.value / 2)
  const last = grown.value * n.value
  const step = (R.value * (1 - INNER)) / n.value
  g.lineWidth = Math.max(step * 1.5, 0.75)
  for (let i = 0; i < last; i++) {
    const [bed, wake, score] = [s.value.bed_min[i], s.value.wake_min[i], s.value.sleep_score[i]]
    if (bed == null) continue
    g.strokeStyle = css(paint(((score ?? 70) - LOW) / (HIGH - LOW)), 0.62)
    g.beginPath()
    g.arc(0, 0, radius(i), angle(bed), angle(wake))
    g.stroke()
  }
  g.globalCompositeOperation = 'lighter'
  g.lineCap = 'round'
  g.lineWidth = Math.max(2.2, size.value / 230)
  g.strokeStyle = 'rgba(255, 160, 60, .85)'
  g.shadowColor = '#ff8a2e'
  g.shadowBlur = 7
  for (const [i, , start, minutes] of props.health.runs) {
    if (i > last) break
    g.beginPath()
    g.arc(0, 0, radius(i), angle(start), angle(start + Math.max(6, minutes)))
    g.stroke()
  }
  g.shadowBlur = 0
  g.globalCompositeOperation = 'source-over'
}
let stopTween = () => {}
let stopSeen = () => {}
let ro = null
let timer = 0
const clockAt = ref(new Date())
onMounted(() => {
  ro = new ResizeObserver(([e]) => { size.value = Math.round(e.contentRect.width); draw() })
  ro.observe(box.value)
  stopSeen = onceVisible(box.value, () => { stopTween = tween(2600, (t) => { grown.value = t; draw() }, { easing: ease.inOut }) }, 0.35)
  timer = setInterval(() => (clockAt.value = new Date()), 30000)
})
onBeforeUnmount(() => { stopTween(); stopSeen(); ro?.disconnect(); clearInterval(timer) })
watch(() => props.health, draw)

const xy = (minute, r) => ({ x: size.value / 2 + Math.cos(angle(minute)) * r, y: size.value / 2 + Math.sin(angle(minute)) * r })
const ticks = computed(() => Array.from({ length: 24 }, (_, h) => ({ h, a: xy(h * 60, R.value + (h % 6 ? 3 : 2)), b: xy(h * 60, R.value + (h % 6 ? 7 : 10)), t: xy(h * 60, R.value + 18) })))
const hand = computed(() => { const t = clockAt.value.getHours() * 60 + clockAt.value.getMinutes(); return { a: xy(t, R.value * INNER), b: xy(t, R.value + 4) } })
const years = computed(() => {
  const out = []
  for (let y = +props.health.start.slice(0, 4) + 1; y <= +props.health.today.slice(0, 4); y++) {
    const i = Math.round((new Date(`${y}-01-01T12:00`) - new Date(`${props.health.start}T12:00`)) / 86400000)
    if (i > 0 && i < n.value) out.push({ y, r: radius(i), at: xy(15.6 * 60, radius(i)) })
  }
  return out
})
function point(e) {
  const b = box.value.getBoundingClientRect()
  const r = Math.hypot(e.clientX - b.left - size.value / 2, e.clientY - b.top - size.value / 2) / R.value
  const i = Math.floor(((r - INNER) / (1 - INNER)) * n.value)
  pointed.value = i >= 0 && i < n.value && s.value.bed_min[i] != null ? i : null
}
const runsBy = computed(() => new Map(props.health.runs.map((r) => [r[0], r])))
const centre = computed(() => {
  const i = pointed.value
  if (i == null) return { head: 'En moyenne', a: hour(rhythm.value.now?.bed), b: hour(rhythm.value.now?.wake), foot: 'ces 90 dernières nuits' }
  const run = runsBy.value.get(i)
  return { head: dayCompact(addDays(props.health.start, i)), a: hour(s.value.bed_min[i]), b: hour(s.value.wake_min[i]), foot: run ? `${num(run[1], 1)} km à ${hour(run[2])}` : `score ${num(s.value.sleep_score[i])}` }
})
const gap = (v) => `${v >= 0 ? '+' : '−'}${Math.abs(v)} min`
</script>

<template>
  <HudPanel title="L'horloge de tes jours" subtitle="Un cercle par journée : le premier jour au centre, aujourd'hui au bord">
    <template #actions><span class="legend small num faint">score {{ LOW }}<i :style="{ background: `linear-gradient(90deg, ${SCORE.join(', ')})` }" />{{ HIGH }}</span><span class="legend small faint"><i class="run" />course</span></template>
    <div ref="box" class="box" role="img" aria-label="Horaires de tes nuits et de tes courses depuis le début" @pointermove="point" @pointerleave="pointed = null">
      <canvas ref="canvas" />
      <svg v-if="size" :viewBox="`0 0 ${size} ${size}`">
        <circle v-for="y in years" :key="y.y" :cx="size / 2" :cy="size / 2" :r="y.r" class="year" />
        <text v-for="y in years" :key="`t${y.y}`" :x="y.at.x" :y="y.at.y" class="ytext">{{ y.y }}</text>
        <template v-for="t in ticks" :key="t.h"><line :x1="t.a.x" :y1="t.a.y" :x2="t.b.x" :y2="t.b.y" class="tick" /><text v-if="t.h % 3 === 0" :x="t.t.x" :y="t.t.y" class="hour" :class="{ strong: t.h % 6 === 0 }">{{ t.h }} h</text></template>
        <circle v-if="pointed != null" :cx="size / 2" :cy="size / 2" :r="radius(pointed)" class="ring" />
        <line :x1="hand.a.x" :y1="hand.a.y" :x2="hand.b.x" :y2="hand.b.y" class="hand" />
      </svg>
      <div class="centre"><span class="small muted">{{ centre.head }}</span><b class="num">{{ centre.a }}</b><b class="num">{{ centre.b }}</b><span v-if="roomy" class="small faint">{{ centre.foot }}</span></div>
    </div>
    <dl v-if="rhythm.now" class="num">
      <div><dt>Coucher</dt><dd>{{ hour(rhythm.now.bed) }}</dd><span v-if="rhythm.then" class="small faint">{{ hour(rhythm.then.bed) }} à tes débuts</span></div>
      <div><dt>Le week-end</dt><dd>{{ gap(rhythm.now.bed_weekend - rhythm.now.bed_week) }}</dd><span class="small faint">plus {{ rhythm.now.bed_weekend >= rhythm.now.bed_week ? 'tard' : 'tôt' }} qu'en semaine</span></div>
      <div><dt>Régularité</dt><dd>±{{ num(rhythm.now.spread) }} min</dd><span v-if="rhythm.then" class="small" :class="rhythm.now.spread <= rhythm.then.spread ? 'up' : 'watch'">±{{ num(rhythm.then.spread) }} à tes débuts</span></div>
    </dl>
  </HudPanel>
</template>

<style scoped>
.box { position: relative; width: 100%; max-width: 640px; margin: 0 auto; aspect-ratio: 1; } canvas, svg { position: absolute; inset: 0; width: 100%; height: 100%; }
svg { overflow: visible; } canvas { filter: drop-shadow(0 0 14px rgba(120, 100, 255, 0.35)); }
.tick { stroke: rgba(126, 203, 255, 0.4); } .hour { fill: var(--ink-3); font-size: 12px; text-anchor: middle; dominant-baseline: central; } .strong { fill: var(--ink); font-weight: 600; font-size: 13px; }
.year { fill: none; stroke: rgba(200, 225, 255, 0.28); stroke-dasharray: 2 5; } .ytext { fill: var(--ink-2); font-size: 12px; text-anchor: middle; dominant-baseline: central; paint-order: stroke; stroke: #060d18; stroke-width: 5px; }
.ring { fill: none; stroke: #fff; stroke-width: 1.4; } .hand { stroke: #fff; stroke-width: 2; stroke-linecap: round; filter: drop-shadow(0 0 6px var(--accent)); }
.centre { position: absolute; inset: 36%; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; pointer-events: none; line-height: 1.3; white-space: nowrap; } .centre b { font-size: clamp(16px, 1.25vw, 23px); font-weight: 500; line-height: 1.15; }
.legend { display: inline-flex; align-items: center; gap: 7px; white-space: nowrap; } .legend i { width: 54px; height: 6px; border-radius: 6px; } .legend .run { width: 14px; height: 4px; background: #ffa03c; box-shadow: 0 0 8px #ff8a2e; }
dl { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 0; } dt { font-size: 13px; color: var(--ink-2); } dd { margin: 0; font-size: 21px; font-weight: 500; white-space: nowrap; }
</style>
