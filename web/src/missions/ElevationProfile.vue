<script setup>
// Profil altimétrique coloré par la mesure choisie, synchronisé avec la carte (survol, lecture, glisser).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { css } from '../lib/colors'
import { FONT } from '../lib/charts'
import { clamp } from '../lib/motion'
import { num } from '../lib/format'
import { indexAt } from './metrics'

const props = defineProps({ track: Object, paint: Object, cursor: Number, highlights: { type: Array, default: () => [] }, playing: Boolean })
const emit = defineEmits(['hover', 'seek'])
const box = ref(null)
const canvas = ref(null)
const size = ref({ w: 1, h: 1 })
const TOP = 16
const BOTTOM = 20

const total = computed(() => props.track.dist.at(-1) || 1)
const range = computed(() => {
  const alt = props.track.alt
  let [lo, hi] = [Infinity, -Infinity]
  for (const a of alt) { if (a < lo) lo = a; if (a > hi) hi = a }
  const pad = Math.max(0, 40 - (hi - lo)) / 2 // terrain plat : ne pas étirer quelques mètres sur toute la hauteur
  return { lo: lo - pad, hi: hi + pad, min: lo, max: hi }
})
const yOf = (alt) => size.value.h - BOTTOM - ((alt - range.value.lo) / (range.value.hi - range.value.lo)) * (size.value.h - TOP - BOTTOM) * 0.94 - 4
const altAt = (i) => { const a = Math.floor(i); const b = Math.min(a + 1, props.track.alt.length - 1); return props.track.alt[a] + (props.track.alt[b] - props.track.alt[a]) * (i - a) }
const distAt = (i) => { const a = Math.floor(i); const b = Math.min(a + 1, props.track.dist.length - 1); return props.track.dist[a] + (props.track.dist[b] - props.track.dist[a]) * (i - a) }
const spot = (i) => ({ x: (distAt(i) / total.value) * 100, y: yOf(altAt(i)) })
const head = computed(() => (props.cursor == null ? null : spot(props.cursor)))

function draw() {
  if (!canvas.value || !props.paint) return
  const { w, h } = size.value
  const dpr = Math.min(devicePixelRatio, 2)
  canvas.value.width = Math.round(w * dpr)
  canvas.value.height = Math.round(h * dpr)
  const c = canvas.value.getContext('2d')
  c.scale(dpr, dpr)
  const points = []
  for (let x = 0; x <= w; x++) {
    const i = indexAt(props.track.dist, (x / w) * total.value)
    points.push([x, yOf(altAt(i)), css(props.paint.rgb(Math.round(i)))])
  }
  for (const [x, y, fill] of points) { c.fillStyle = fill; c.fillRect(x, y, 1.2, h - BOTTOM - y) }
  // fondu vers le bas
  c.globalCompositeOperation = 'destination-in'
  const fade = c.createLinearGradient(0, TOP, 0, h - BOTTOM)
  fade.addColorStop(0, 'rgba(0,0,0,.75)')
  fade.addColorStop(1, 'rgba(0,0,0,.06)')
  c.fillStyle = fade
  c.fillRect(0, 0, w, h)
  c.globalCompositeOperation = 'source-over'
  c.lineWidth = 2.4
  c.lineJoin = 'round'
  for (let k = 0; k < points.length - 1; k += 2) {
    const [a, b, e] = [points[k], points[k + 1], points[Math.min(k + 2, points.length - 1)]]
    c.strokeStyle = b[2]
    c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineTo(e[0], e[1]); c.stroke()
  }
  // repères de distance
  const km = total.value / 1000
  const step = [1, 2, 5, 10, 20].find((s) => (w / km) * s >= 52) ?? 50
  c.font = `12px ${FONT}`
  c.textAlign = 'center'
  for (let k = step; k < km - step * 0.3; k += step) {
    const x = (k / km) * w
    c.fillStyle = 'rgba(126,203,255,.16)'
    c.fillRect(x, TOP, 1, h - BOTTOM - TOP)
    c.fillStyle = '#7893a8'
    if (w - x > 62) c.fillText(`${k}`, x, h - 5) // la place de la distance totale, à droite
  }
  c.fillStyle = '#7893a8'
  c.textAlign = 'right'
  c.fillText(`${num(km, 1)} km`, w, h - 5)
}

let ro = null
onMounted(() => {
  ro = new ResizeObserver(([e]) => { size.value = { w: Math.max(60, e.contentRect.width), h: Math.max(60, e.contentRect.height) }; draw() })
  ro.observe(box.value)
})
onBeforeUnmount(() => ro?.disconnect())
watch(() => [props.paint, props.track], draw)

let down = false
const where = (e) => { const r = box.value.getBoundingClientRect(); return indexAt(props.track.dist, clamp((e.clientX - r.left) / r.width) * total.value) }
const press = (e) => { down = true; box.value.setPointerCapture(e.pointerId); emit('seek', where(e)) }
const move = (e) => { if (down) emit('seek', where(e)); else if (e.pointerType === 'mouse') emit('hover', where(e)) }
const key = (e) => {
  const step = { ArrowLeft: -1, ArrowRight: 1, PageDown: -10, PageUp: 10 }[e.key]
  if (!step) return
  e.preventDefault()
  emit('seek', indexAt(props.track.dist, clamp(distAt(props.cursor ?? 0) / total.value + step * 0.01) * total.value))
}
</script>

<template>
  <div ref="box" class="profile" role="slider" tabindex="0" aria-label="Position sur le parcours" :aria-valuemin="0" :aria-valuemax="Math.round(total / 100) / 10" :aria-valuenow="Math.round(distAt(cursor ?? 0) / 100) / 10" :aria-valuetext="`Kilomètre ${num(distAt(cursor ?? 0) / 1000, 1)}`"
    @pointerdown="press" @pointermove="move" @pointerup="down = false" @pointercancel="down = false" @pointerleave="!down && emit('hover', null)" @keydown="key">
    <canvas ref="canvas" />
    <span class="alt small faint num" :style="{ top: `${yOf(range.max) - 18}px` }">{{ num(range.max) }} m</span>
    <i v-for="h in highlights" :key="h.key" class="pin" :class="h.key" :style="{ left: `${spot(h.i).x}%`, top: `${spot(h.i).y}px` }" :title="`${h.label} : ${h.value}`" />
    <template v-if="head">
      <i v-if="playing" class="ahead" :style="{ left: `${head.x}%` }" />
      <i class="bar" :style="{ left: `${head.x}%` }" />
      <i class="dot" :style="{ left: `${head.x}%`, top: `${head.y}px` }" />
    </template>
  </div>
</template>

<style scoped>
.profile { position: relative; height: 100%; min-height: 84px; cursor: crosshair; touch-action: pan-y; user-select: none; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
i { position: absolute; pointer-events: none; }
.alt { position: absolute; left: 0; pointer-events: none; text-shadow: 0 0 6px #000; }
.bar { top: 8px; bottom: 20px; width: 2px; margin-left: -1px; background: #fff; opacity: 0.75; box-shadow: 0 0 14px #fff; }
.dot { width: 13px; height: 13px; margin: -6.5px 0 0 -6.5px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 45%, transparent), 0 0 24px 4px var(--accent); }
.ahead { top: 0; right: 0; bottom: 20px; background: rgba(4, 9, 17, 0.62); }
.pin { width: 9px; height: 9px; margin: -4.5px 0 0 -4.5px; border-radius: 50%; border: 2px solid #fff; background: #07111d; }
</style>
