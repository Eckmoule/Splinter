<script setup>
// Grands totaux, avec une comparaison parlante. (Les tortues comptent en pizzas.)
import { computed } from 'vue'
import { compact, num, plural } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'

const props = defineProps({ totals: Object, streak: Object })
const PIZZA_KCAL = 900
const FLOOR_M = 3
const tiles = computed(() => {
  const t = props.totals
  const days = Math.floor(t.hours / 24)
  return [
    { icon: 'mont', tint: 'orange', label: 'Dénivelé gravi', value: t.d_plus, unit: 'm', note: `${num(t.everest, 1)} fois l'Everest` },
    { icon: 'temps', tint: 'blue', label: 'Temps à courir', value: t.hours, unit: 'h', note: `${plural(days, 'jour')} et ${num(t.hours - days * 24)} h sans s'arrêter` },
    { icon: 'pas', tint: 'cyan', label: 'Pas', value: t.steps, unit: '', format: compact, note: `${num(t.steps_km)} km, ${num(t.earth_steps_pct)} % du tour de la Terre` },
    { icon: 'sommet', tint: 'mint', label: 'Étages montés', value: t.floors, unit: '', note: `${num((t.floors * FLOOR_M) / 1000, 1)} km à la verticale` },
    { icon: 'feu', tint: 'rose', label: 'Calories actives', value: t.active_kcal, unit: 'kcal', note: `${num(t.active_kcal / PIZZA_KCAL)} pizzas brûlées` },
    { icon: 'lune', tint: 'violet', label: 'Sommeil', value: t.sleep_hours, unit: 'h', note: `${num(t.nights)} nuits mesurées` },
    ...(t.heart ? [{ icon: 'coeur', tint: 'rose', label: 'Battements de cœur', value: t.heart.total, unit: '', format: compact,
      note: t.heart.saved_per_day > 0 ? `${num(t.heart.saved_per_day)} de moins par jour qu'à tes débuts` : `${num(t.heart.per_day)} par jour` }] : []),
    { icon: 'cible', tint: 'gold', label: 'Semaines actives', value: props.streak.active_weeks, unit: `/ ${props.streak.weeks}`, note: `record : ${plural(props.streak.best, 'semaine')} d'affilée` },
  ]
})
</script>

<template>
  <div class="band">
    <HudPanel v-for="(t, i) in tiles" :key="t.label" class="tile" :delay="i * 55" :style="{ '--accent': `var(--${t.tint})` }">
      <span class="top"><Icon :name="t.icon" :size="20" /><span class="small muted">{{ t.label }}</span></span>
      <strong><CountUp :value="t.value" :format="t.format" :ms="2000" /><small>{{ t.unit }}</small></strong>
      <span class="small faint">{{ t.note }}</span>
    </HudPanel>
  </div>
</template>

<style scoped>
.band { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 14px; }
.tile { padding: 16px 18px; gap: 6px; }
.top { display: flex; align-items: center; gap: 9px; }
.top svg { color: var(--accent); filter: drop-shadow(0 0 8px var(--accent)); }
strong { font-size: 33px; font-weight: 500; line-height: 1.1; white-space: nowrap; }
small { font-size: 14px; color: var(--ink-3); font-weight: 400; margin-left: 6px; }
@media (max-width: 1800px) { .band { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (max-width: 860px) { .band { grid-template-columns: repeat(2, minmax(0, 1fr)); } strong { font-size: 25px; } .tile { padding: 13px; } }
</style>
