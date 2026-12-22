<script setup>
// Anneau segmenté : `value` sur 100, dégradé lumineux, contenu libre au centre.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ease, lerp, onceVisible, tween } from '../lib/motion'

const props = defineProps({ value: Number, size: { type: Number, default: 180 }, ticks: { type: Number, default: 60 }, thick: { type: Number, default: 12 }, from: String, to: String, label: String })
const el = ref(null)
const shown = ref(0)
let stopTween, stopWatch
const run = () => {
  stopTween?.()
  const start = shown.value
  stopTween = tween(1500, (t) => (shown.value = lerp(start, props.value ?? 0, t)), { easing: ease.outQuart })
}
onMounted(() => { stopWatch = onceVisible(el.value, run) })
onBeforeUnmount(() => { stopTween?.(); stopWatch?.() })
watch(() => props.value, run)

const id = `ring-${Math.random().toString(36).slice(2, 8)}`
const r = computed(() => props.size / 2 - props.thick / 2 - 10)
const c = computed(() => props.size / 2)
const len = computed(() => 2 * Math.PI * r.value)
const dash = computed(() => { const unit = len.value / props.ticks; return `${unit * 0.62} ${unit * 0.38}` })
const tip = computed(() => { const a = (shown.value / 100) * 2 * Math.PI - Math.PI / 2; return { x: c.value + r.value * Math.cos(a), y: c.value + r.value * Math.sin(a) } })
</script>

<template>
  <div ref="el" class="ring" :style="{ width: `${size}px`, height: `${size}px` }" role="img" :aria-label="label">
    <svg :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <defs>
        <linearGradient :id="id" x1="0" y1="1" x2="1" y2="0"><stop offset="0" :stop-color="from ?? 'var(--accent)'" /><stop offset="1" :stop-color="to ?? 'var(--accent-2)'" /></linearGradient>
        <mask :id="`${id}-m`"><circle :cx="c" :cy="c" :r="r" fill="none" stroke="#fff" :stroke-width="thick" :stroke-dasharray="dash" :transform="`rotate(-90 ${c} ${c})`" /></mask>
      </defs>
      <circle :cx="c" :cy="c" :r="r + thick / 2 + 6" fill="none" stroke="var(--line)" stroke-width="1" />
      <g :mask="`url(#${id}-m)`">
        <circle :cx="c" :cy="c" :r="r" fill="none" stroke="rgba(126,203,255,.13)" :stroke-width="thick" />
        <circle :cx="c" :cy="c" :r="r" fill="none" :stroke="`url(#${id})`" :stroke-width="thick" :stroke-dasharray="`${(len * shown) / 100} ${len}`" :transform="`rotate(-90 ${c} ${c})`" />
      </g>
      <circle v-if="shown > 1" class="tip" :cx="tip.x" :cy="tip.y" r="4" :fill="to ?? 'var(--accent-2)'" />
    </svg>
    <div class="inner"><slot /></div>
  </div>
</template>

<style scoped>
.ring { position: relative; flex: none; }
svg { width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 0 14px color-mix(in srgb, var(--accent) 45%, transparent)); }
.tip { filter: drop-shadow(0 0 8px var(--accent-2)); }
.inner { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
</style>
