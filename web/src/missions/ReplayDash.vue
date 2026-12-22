<script setup>
// Tableau de bord de la lecture : cœur, allure, pente, distance et temps, en couleur quand ça chauffe.
import { computed } from 'vue'
import { clock, fixed, num, pace, signed } from '../lib/format'
import Icon from '../ui/Icon.vue'

const props = defineProps({ here: Object, total: Number, zones: Object })

const heart = computed(() => {
  const hr = props.here.hr
  const z = props.zones
  if (!hr || !z) return { text: hr ? 'bpm' : 'pas de mesure', tone: '' }
  if (hr < z.easy) return { text: 'facile', tone: 'cool' }
  if (hr < 0.95 * z.threshold) return { text: 'modéré', tone: 'mild' }
  if (hr < 1.02 * z.threshold) return { text: 'au seuil', tone: 'warm' }
  return { text: 'zone rouge', tone: 'hot' }
})
const grade = computed(() => Math.round(props.here.grade ?? 0) || 0) // jamais « −0 »
const slope = computed(() => {
  const g = grade.value
  const a = Math.abs(g)
  if (a < 3) return { text: 'plat', tone: '' }
  if (g > 0) return a < 8 ? { text: 'montée', tone: 'mild-up' } : a < 15 ? { text: 'montée raide', tone: 'warm' } : { text: 'très raide', tone: 'hot' }
  return a < 8 ? { text: 'descente', tone: 'down' } : a < 15 ? { text: 'descente raide', tone: 'down2' } : { text: 'très raide', tone: 'down3' }
})
const speed = computed(() => (props.here.pace ? 3600 / props.here.pace : 0))
</script>

<template>
  <div class="dash num" role="group" aria-label="Tableau de bord de la sortie">
    <div class="tile" :class="heart.tone"><span><Icon name="coeur" :size="15" />Cœur</span><b>{{ here.hr ? num(here.hr) : '–' }}<small>bpm</small></b><em>{{ heart.text }}</em></div>
    <div class="tile"><span><Icon name="eclair" :size="15" />Allure</span><b>{{ here.pace ? pace(here.pace) : 'arrêt' }}<small v-if="here.pace">/km</small></b><em>{{ speed ? `${fixed(speed, 1)} km/h` : '' }}</em></div>
    <div class="tile" :class="slope.tone"><span><Icon name="mont" :size="15" />Pente</span><b>{{ signed(grade) }}<small>%</small></b><em>{{ slope.text }}</em></div>
    <div class="tile"><span><Icon name="route" :size="15" />Distance</span><b>{{ fixed(here.km, 2) }}<small>km</small></b><em>sur {{ fixed(total, 1) }} km</em></div>
    <div class="tile"><span><Icon name="temps" :size="15" />Temps</span><b>{{ clock(here.time) }}</b><em>{{ num(here.alt) }} m d'altitude</em></div>
  </div>
</template>

<style scoped>
.dash { display: flex; gap: 8px; }
.tile { --c: var(--line-2); min-width: 0; flex: 1; max-width: 170px; display: flex; flex-direction: column; padding: 6px 12px 7px; border-radius: 12px; border: 1px solid var(--line); border-left: 3px solid var(--c); background: rgba(5, 11, 20, 0.86); line-height: 1.15; transition: border-color 0.3s, box-shadow 0.3s; }
.tile span { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-3); }
.tile span :deep(svg) { color: var(--c); }
.tile b { font-size: 22px; font-weight: 500; white-space: nowrap; color: var(--ink); transition: color 0.3s; }
.tile small { font-size: 12px; color: var(--ink-3); font-weight: 400; margin-left: 4px; }
.tile em { font-style: normal; font-size: 12px; color: var(--ink-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-height: 1.15em; }
.cool { --c: var(--mint); }
.mild { --c: var(--cyan); }
.mild-up { --c: var(--gold); }
.down { --c: var(--cyan); } .down2 { --c: var(--blue); } .down3 { --c: var(--violet); }
.warm { --c: var(--orange); box-shadow: 0 0 22px -8px var(--orange); } .warm b { color: var(--orange); }
.hot { --c: var(--bad); box-shadow: 0 0 26px -6px var(--bad); } .hot b { color: var(--bad); }
.down3 b { color: var(--violet); }
@media (max-width: 860px) { .dash { gap: 5px; } .tile { padding: 5px 7px; } .tile b { font-size: 15px; } .tile span, .tile em { font-size: 10.5px; } .tile small { display: none; } .tile span :deep(svg) { display: none; } }
@media (max-width: 520px) { .tile em { display: none; } .tile { padding: 5px 6px 6px; } }  /* la couleur du bord garde le sens (zone, pente) */
</style>
