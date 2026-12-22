<script setup>
// Une constante : valeur du jour, tendance de 45 jours, et sa position par rapport à ta normale (bande claire).
import { compact, dayShort, num } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Spark from '../ui/Spark.vue'

const props = defineProps({ vital: Object, delay: Number })
const STATE = { good: ['▲', "mieux que d'habitude", 'up'], watch: ['●', 'à surveiller', 'watch'], neutral: ['●', 'dans ta normale', 'faint'] }
const digits = props.vital.key === 'respiration' ? 1 : 0
const show = (v) => num(v, digits)
</script>

<template>
  <HudPanel :domain="vital.domain" :delay="delay" class="tile">
    <span class="small muted">{{ vital.label }}</span>
    <strong><CountUp :value="vital.value" :format="show" /><small>{{ vital.unit }}</small></strong>
    <Spark :points="vital.spark" :low="vital.low" :high="vital.high" :height="44" color="var(--accent)" />
    <span v-if="vital.state" class="state" :class="STATE[vital.state][2]" :title="`Ta normale : ${compact(vital.low)} à ${compact(vital.high)} · relevé du ${dayShort(vital.date)}`">{{ STATE[vital.state][0] }} {{ STATE[vital.state][1] }}</span>
  </HudPanel>
</template>

<style scoped>
.tile { padding: 14px 16px; gap: 6px; }
strong { font-size: 30px; font-weight: 500; line-height: 1.05; white-space: nowrap; }
small { font-size: 13px; color: var(--ink-3); margin-left: 5px; font-weight: 400; }
.state { font-size: 12.5px; }
</style>
