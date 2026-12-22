<script setup>
// Les courses mises en avant, de la plus récente à la plus ancienne.
import { ref } from 'vue'
import { clock, dayCompact, num } from '../lib/format'
import Silhouette from './Silhouette.vue'

defineProps({ races: Array, selected: Number })
const over = ref(null)
</script>

<template>
  <ul class="strip">
    <li v-for="r in races" :key="r.id">
      <a :href="`#/missions/${r.id}`" :class="{ on: r.id === selected }" :aria-current="r.id === selected" @pointerenter="over = r.id" @pointerleave="over = null">
        <Silhouette :thumb="r.thumb" :spin="over === r.id" />
        <b>{{ r.name }}</b>
        <span class="small faint">{{ dayCompact(r.date) }} · {{ clock(r.elapsed_s) }}</span>
        <span class="num size">{{ num(r.km, 1) }} <small>km</small> {{ num(r.d_plus) }} <small>m D+</small></span>
      </a>
    </li>
  </ul>
</template>

<style scoped>
.strip { grid-column: 1 / -1; list-style: none; margin: 0; padding: 4px 2px 8px; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(152px, 1fr); gap: 12px; overflow-x: auto; scroll-snap-type: x proximity; }
li { scroll-snap-align: start; min-width: 0; }
a { display: flex; flex-direction: column; gap: 2px; height: 100%; padding: 10px 12px 14px; border-radius: 18px; border: 1px solid var(--line); text-decoration: none; background: linear-gradient(170deg, rgba(40, 34, 30, 0.45), rgba(8, 16, 28, 0.7) 55%); transition: border-color 0.25s, box-shadow 0.25s, transform 0.25s; }
a:hover { border-color: color-mix(in srgb, var(--accent) 60%, transparent); transform: translateY(-3px); }
a.on { border-color: var(--accent); box-shadow: 0 0 34px -10px var(--accent), inset 0 0 40px -22px var(--accent); }
b { font-weight: 500; font-size: 15px; line-height: 1.25; min-height: 2.5em; text-wrap: balance; }
.size { font-size: 16px; font-weight: 500; white-space: nowrap; margin-top: auto; } small { color: var(--ink-3); font-size: 12px; font-weight: 400; margin-right: 3px; }
</style>
