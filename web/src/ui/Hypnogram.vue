<script setup>
// Nuit détaillée : phases en ruban, FC en surimpression. `night` : { minutes, stages, hr, start_local_ms }
import { computed } from 'vue'
const props = defineProps({ night: Object, height: { type: Number, default: 120 }, axis: { type: Boolean, default: true } })
const LEVEL = { awake: 0, rem: 1, light: 2, deep: 3 }
const COLOR = { awake: '#ffd56a', rem: '#ff6aa2', light: '#6f9dff', deep: '#8a5cff' }
const W = 600
const H = computed(() => props.height - (props.axis ? 20 : 0))
const x = (m) => (m / props.night.minutes) * W
const band = computed(() => H.value / 4)
const blocks = computed(() => props.night.stages.map(([a, b, s]) => ({ x: x(a), w: Math.max(1, x(b) - x(a)), y: LEVEL[s] * band.value + 3, c: COLOR[s], s })))
const links = computed(() => blocks.value.slice(1).map((b, i) => ({ x: b.x, y1: blocks.value[i].y + band.value / 2 - 3, y2: b.y + band.value / 2 - 3 })))
const hr = computed(() => {
  const pts = props.night.hr ?? []
  if (pts.length < 5) return ''
  const v = pts.map((p) => p[1])
  const [lo, hi] = [Math.min(...v) - 2, Math.max(...v) + 2]
  return pts.map(([m, b], i) => `${i ? 'L' : 'M'}${x(m).toFixed(1)} ${(H.value - ((b - lo) / (hi - lo)) * H.value).toFixed(1)}`).join('')
})
const hours = computed(() => {
  const start = new Date(props.night.start_local_ms)
  const first = 60 - start.getUTCMinutes()
  const out = []
  for (let m = first; m < props.night.minutes; m += 60) out.push({ x: x(m), t: `${(start.getUTCHours() + 1 + Math.round((m - first) / 60)) % 24} h` })
  return out
})
</script>

<template>
  <div class="wrap" :style="{ minHeight: `${height}px` }">
  <svg class="hyp" :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" aria-label="Phases de la nuit">
    <line v-for="h in hours" :key="h.x" :x1="h.x" :x2="h.x" y1="0" :y2="H" stroke="rgba(126,203,255,.08)" vector-effect="non-scaling-stroke" />
    <line v-for="(l, i) in links" :key="i" :x1="l.x" :x2="l.x" :y1="l.y1" :y2="l.y2" stroke="rgba(190,215,255,.28)" vector-effect="non-scaling-stroke" />
    <rect v-for="(b, i) in blocks" :key="i" class="b" :x="b.x" :width="b.w" :y="b.y" :height="band - 6" :fill="b.c" rx="2" :style="{ animationDelay: `${(b.x / W) * 900}ms` }" />
    <path v-if="hr" :d="hr" fill="none" stroke="#eaf6ff" stroke-opacity=".5" stroke-width="1.2" vector-effect="non-scaling-stroke" />
  </svg>
  <div v-if="axis" class="ax"><span v-for="(h, i) in hours" v-show="i % 2 === 0" :key="h.x" :style="{ left: `${(h.x / W) * 100}%` }">{{ h.t }}</span></div>
  </div>
</template>

<style scoped>
.wrap { display: flex; flex-direction: column; flex: 1; gap: 4px; }
.hyp { width: 100%; flex: 1; min-height: 0; display: block; overflow: visible; }
.b { animation: pop 0.5s both; filter: drop-shadow(0 0 4px currentColor); }
@keyframes pop { from { opacity: 0; } }
.ax { position: relative; height: 16px; flex: none; font-size: 11.5px; color: var(--ink-3); } .ax span { position: absolute; transform: translateX(-50%); }
</style>
