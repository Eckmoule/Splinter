<script setup>
// Silhouette 3D d'un tracé (mur vu en perspective) ; elle pivote quand on la survole.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { still } from '../lib/motion'

const props = defineProps({ thumb: Array, spin: Boolean, lift: { type: Number, default: 30 } }) // thumb : [[x, y, altitude]] de 0 à 100
const angle = ref(-0.5)
let raf = 0
watch(() => props.spin, (on) => {
  cancelAnimationFrame(raf)
  if (!on || still.value) return
  let last = performance.now()
  const turn = (now) => { angle.value += ((now - last) / 1000) * 0.9; last = now; raf = requestAnimationFrame(turn) }
  raf = requestAnimationFrame(turn)
})
onBeforeUnmount(() => cancelAnimationFrame(raf))

const shape = computed(() => {
  const [c, s] = [Math.cos(angle.value), Math.sin(angle.value)]
  const pts = props.thumb.map(([x, y, z]) => { const [u, v] = [x - 50, y - 50]; return { x: 60 + (u * c - v * s) * 0.82, y: 62 + (u * s + v * c) * 0.46, h: 6 + (z / 100) * props.lift } })
  const top = pts.map((p) => `${p.x.toFixed(1)} ${(p.y - p.h).toFixed(1)}`)
  const foot = pts.map((p) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
  const wall = []
  for (let i = 0; i < pts.length - 1; i++) wall.push(`M${foot[i]}L${top[i]}L${top[i + 1]}L${foot[i + 1]}Z`)
  return { top: `M${top.join('L')}`, foot: `M${foot.join('L')}`, wall: wall.join('') }
})
</script>

<template>
  <svg viewBox="0 0 120 100" aria-hidden="true">
    <path class="wall" :d="shape.wall" /><path class="foot" :d="shape.foot" /><path class="soft" :d="shape.top" /><path class="top" :d="shape.top" />
  </svg>
</template>

<style scoped>
svg { display: block; width: 100%; height: auto; overflow: visible; }
path { fill: none; stroke-linejoin: round; stroke-linecap: round; }
.wall { fill: color-mix(in srgb, var(--accent) 17%, transparent); }
.foot { stroke: color-mix(in srgb, var(--accent) 45%, transparent); stroke-width: 0.8; }
.soft { stroke: var(--accent); stroke-width: 4.5; opacity: 0.2; }
.top { stroke: color-mix(in srgb, var(--accent-2) 82%, #fff); stroke-width: 1.7; }
</style>
