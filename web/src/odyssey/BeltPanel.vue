<script setup>
// Ceintures : le rang monte avec les kilomètres. La suivante est datée au rythme des 12 dernières semaines.
import { computed } from 'vue'
import { addDays, daysBetween, month, num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ belt: Object, runs: Array, today: String })
const PERIOD = 84
const eta = computed(() => {
  if (!props.belt.next) return null
  const km = props.runs.filter((r) => daysBetween(r.date, props.today) < PERIOD).reduce((s, r) => s + r.km, 0)
  return km > 5 ? { date: addDays(props.today, Math.ceil((props.belt.next.left / km) * PERIOD)), week: (km / PERIOD) * 7 } : null
})
const steps = computed(() => props.belt.all.slice(0, Math.max(7, props.belt.rank + 3)))
const short = (b) => (b.km >= 4000 ? b.name.split(', ')[1] : b.name)
</script>

<template>
  <HudPanel title="Ton rang" live>
    <div class="hero" :style="{ '--belt': belt.color }">
      <svg viewBox="0 0 240 110" aria-hidden="true">
        <defs><linearGradient id="cloth" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38" /><stop offset=".5" stop-color="#fff" stop-opacity="0" /><stop offset="1" stop-color="#000" stop-opacity=".45" /></linearGradient></defs>
        <g v-for="(fill, i) in ['var(--belt)', 'url(#cloth)']" :key="i" :fill="fill" :stroke="i ? 'rgba(255,255,255,.22)' : 'none'" stroke-width=".7">
          <path d="M0 34c40 9 70 9 98 3v21C70 64 40 64 0 55ZM240 34c-40 9-70 9-98 3v21c28 6 58 6 98-3Z" />
          <path d="M108 56 72 104l22 5 24-44M132 56l36 48-22 5-24-44" />
          <path d="M96 30c16-5 32-5 48 0v34c-16 5-32 5-48 0Z" />
        </g>
      </svg>
      <div><strong>Ceinture {{ belt.name }}</strong><span class="muted small">gagnée à {{ num(belt.from_km) }} km</span></div>
    </div>
    <div v-if="belt.next" class="next">
      <div class="row"><span>Prochaine : <b>{{ belt.next.name }}</b></span><span class="num"><b>{{ num(belt.next.left) }}</b> km restants</span></div>
      <i class="bar"><u :style="{ width: `${belt.next.progress}%` }" /></i>
      <p v-if="eta" class="small faint">À ton rythme des 12 dernières semaines ({{ num(eta.week) }} km par semaine), tu la noues en <b>{{ month(eta.date) }}</b>.</p>
    </div>
    <ol>
      <li v-for="(b, i) in steps" :key="b.km" :class="{ on: i <= belt.rank, now: i === belt.rank }" :title="`Ceinture ${b.name} : ${num(b.km)} km`">
        <i :style="{ '--c': b.color }" /><span>{{ short(b) }}</span><small class="num">{{ num(b.km) }}</small>
      </li>
    </ol>
  </HudPanel>
</template>

<style scoped>
.hero { display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center; }
.hero svg { width: min(250px, 80%); filter: drop-shadow(0 10px 18px rgba(0, 0, 0, 0.6)) drop-shadow(0 0 26px color-mix(in srgb, var(--belt) 55%, transparent)); }
strong { display: block; font-size: 27px; font-weight: 500; }
.next { display: flex; flex-direction: column; gap: 8px; }
.row { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
b { font-weight: 500; color: var(--ink); }
.bar { height: 9px; border-radius: 9px; background: rgba(126, 203, 255, 0.12); overflow: hidden; }
.bar u { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, var(--accent), var(--accent-2)); box-shadow: 0 0 16px var(--accent); transition: width 1.4s cubic-bezier(0.2, 0.8, 0.2, 1); }
ol { list-style: none; margin: auto 0 0; padding: 0; display: flex; justify-content: space-between; gap: 4px; }
li { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 3px; font-size: 12px; color: var(--ink-3); opacity: 0.55; }
li.on { opacity: 1; color: var(--ink-2); }
li i { width: 100%; max-width: 34px; height: 12px; border-radius: 3px; background: linear-gradient(rgba(255, 255, 255, 0.3), transparent 50%, rgba(0, 0, 0, 0.35)), var(--c); border: 1px solid rgba(255, 255, 255, 0.25); }
li.now { color: var(--ink); }
li.now i { box-shadow: 0 0 0 2px var(--bg), 0 0 0 4px var(--accent-2), 0 0 18px var(--accent-2); }
li small { font-size: 11px; }
@media (max-width: 860px) { li span { display: none; } }
</style>
