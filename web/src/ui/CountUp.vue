<script setup>
// Nombre qui défile jusqu'à sa valeur quand il entre à l'écran, puis à chaque changement.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { num } from '../lib/format'
import { ease, lerp, onceVisible, tween } from '../lib/motion'

const props = defineProps({ value: Number, digits: { type: Number, default: 0 }, ms: { type: Number, default: 1500 }, format: Function, from: { type: Number, default: 0 }, delay: { type: Number, default: 0 } })
const el = ref(null)
const text = ref(show(props.from))
let current = props.from
let stopTween = null
let stopWatch = null
let seen = false

function show(v) { return props.format ? props.format(v) : num(v, props.digits) }
function run(ms) {
  stopTween?.()
  const start = current
  if (props.value == null) { text.value = '–'; return }
  stopTween = tween(ms, (t) => { current = lerp(start, props.value, t); text.value = show(current) }, { easing: ease.outQuart, delay: seen ? 0 : props.delay })
}
onMounted(() => { stopWatch = onceVisible(el.value, () => { run(props.ms); seen = true }, 0) })
onBeforeUnmount(() => { stopTween?.(); stopWatch?.() })
watch(() => props.value, () => seen && run(700))
</script>

<template><span ref="el" class="num">{{ text }}</span></template>
