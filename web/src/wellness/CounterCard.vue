<script setup>
// Un compteur : valeur du jour, écart avec ta normale, 30 derniers jours, moyenne sur 7 jours et sens de la tendance.
import { computed } from 'vue'
import { dayShort, daysBetween, duration, num, signed } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Spark from '../ui/Spark.vue'

const props = defineProps({ counter: Object, today: String, delay: Number })
const COLOR = { hrv_night: '#7c8bff', rhr: 'var(--rose)', stress_avg: 'var(--orange)', sleep_s: 'var(--violet)', bb_wake: 'var(--mint)', tsb: 'var(--cyan)' }
const TREND = { up: ['↗', 'en hausse'], down: ['↘', 'en baisse'], flat: ['→', 'stable'] }

const time = computed(() => props.counter.unit === 's')
const free = computed(() => props.counter.better === 0) // fraîcheur : ni bon ni mauvais sens, mais un signe
const show = (v) => (time.value ? duration(v) : free.value ? signed(v) : num(v))
const full = (v) => `${show(v)}${props.counter.unit && !time.value ? ` ${props.counter.unit}` : ''}`
/** Couleur d'un sens : vert s'il est favorable, orange sinon ; aucune quand il n'y a pas de bon sens. */
const tone = (way) => (!way || free.value ? 'muted' : way * props.counter.better > 0 ? 'up' : 'watch')

const when = computed(() => {
  const n = daysBetween(props.counter.date, props.today)
  return n === 0 ? '' : n === 1 ? 'hier' : dayShort(props.counter.date)
})
const gap = computed(() => {
  const { value, normal, side } = props.counter
  if (normal == null) return null
  const d = value - normal
  return { text: d === 0 ? '=' : time.value ? `${d > 0 ? '+' : '−'}${duration(Math.abs(d))}` : signed(d), tone: tone({ high: 1, low: -1, normal: 0 }[side]) }
})
const trend = computed(() => {
  const t = props.counter.trend
  return t && { icon: TREND[t][0], text: TREND[t][1], tone: tone({ up: 1, down: -1, flat: 0 }[t]) }
})
</script>

<template>
  <HudPanel :delay="delay" class="card" :style="{ '--accent': COLOR[counter.key] }">
    <p class="top small"><span class="muted">{{ counter.label }}</span><span class="faint">{{ counter.zone ?? when }}</span></p>
    <div class="value">
      <strong><CountUp :value="counter.value" :format="show" /><small v-if="counter.unit && !time">{{ counter.unit }}</small></strong>
      <span v-if="gap" class="small" :title="`Ta normale va de ${full(counter.low)} à ${full(counter.high)}`"><b class="num" :class="gap.tone">{{ gap.text }}</b> <span class="faint">vs {{ show(counter.normal) }}</span></span>
    </div>
    <Spark :points="counter.spark" :low="counter.low" :high="counter.high" :height="44" />
    <p class="week small">
      <span class="muted">7 jours <b class="num">{{ counter.week == null ? '–' : full(counter.week) }}</b></span>
      <span v-if="trend" class="trend" :class="trend.tone" :title="`Les 7 jours d'avant : ${full(counter.before)}`"><span aria-hidden="true">{{ trend.icon }}</span> {{ trend.text }}</span>
    </p>
  </HudPanel>
</template>

<style scoped>
.card { padding: 14px 16px; gap: 8px; }
.top, .week { display: flex; justify-content: space-between; gap: 4px 10px; flex-wrap: wrap; }
.value { margin-bottom: auto; display: flex; align-items: baseline; justify-content: space-between; gap: 2px 12px; flex-wrap: wrap; }
strong { font-size: 32px; font-weight: 500; line-height: 1.05; white-space: nowrap; }
strong small { font-size: 14px; color: var(--ink-3); margin-left: 5px; font-weight: 400; }
b { font-weight: 500; } .week b { color: var(--ink); }
.trend { white-space: nowrap; }
@media (max-width: 480px) { .card { padding: 12px; } strong { font-size: 27px; } }
</style>
