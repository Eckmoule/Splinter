<script setup>
// Mini-courbe lumineuse : `points` (null = pas de mesure), bande normale facultative.
import { computed } from 'vue'

const props = defineProps({ points: Array, low: Number, high: Number, width: { type: Number, default: 200 }, height: { type: Number, default: 46 }, color: { type: String, default: 'var(--accent)' } })
const id = `spark-${Math.random().toString(36).slice(2, 8)}`
const scale = computed(() => {
  const known = [...props.points.filter((v) => v != null), ...(props.low != null ? [props.low, props.high] : [])]
  const [lo, hi] = [Math.min(...known), Math.max(...known)]
  const pad = (hi - lo) * 0.12 || 1
  return { x: (i) => (i / (props.points.length - 1)) * (props.width - 8) + 2, y: (v) => props.height - 3 - ((v - lo + pad) / (hi - lo + 2 * pad)) * (props.height - 6) }
})
const path = computed(() => {
  let d = ''
  let pen = false
  props.points.forEach((v, i) => {
    if (v == null) { pen = false; return }
    d += `${pen ? 'L' : 'M'}${scale.value.x(i).toFixed(1)} ${scale.value.y(v).toFixed(1)}`
    pen = true
  })
  return d
})
const last = computed(() => { const i = props.points.findLastIndex((v) => v != null); return i < 0 ? null : { x: scale.value.x(i), y: scale.value.y(props.points[i]) } })
</script>

<template>
  <svg class="spark" :viewBox="`0 0 ${width} ${height}`" :style="{ height: `${height}px` }" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient :id="id"><stop offset="0" :stop-color="color" stop-opacity="0.15" /><stop offset="1" :stop-color="color" /></linearGradient></defs>
    <rect v-if="low != null" x="0" :width="width" :y="scale.y(high)" :height="Math.max(0, scale.y(low) - scale.y(high))" :fill="color" opacity="0.09" rx="3" />
    <path :d="path" fill="none" :stroke="`url(#${id})`" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round" :style="{ filter: `drop-shadow(0 0 5px ${color})` }" />
    <path v-if="last" :d="`M${last.x} ${last.y}h.001`" fill="none" :stroke="color" stroke-width="7" stroke-linecap="round" vector-effect="non-scaling-stroke" />
  </svg>
</template>

<style scoped>.spark { width: 100%; display: block; overflow: visible; }</style>
