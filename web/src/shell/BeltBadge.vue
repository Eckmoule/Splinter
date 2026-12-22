<script setup>
// Rang du coureur : ceinture selon les kilomètres cumulés, et distance avant la suivante.
import { onMounted, ref, watch } from 'vue'
import { dataVersion, load } from '../lib/api'
import { num } from '../lib/format'

const belt = ref(null)
const read = async () => { try { belt.value = (await load('odyssee')).belt } catch { belt.value = null } }
onMounted(read)
watch(dataVersion, read)
</script>

<template>
  <a v-if="belt" class="belt" href="#/odyssee" :title="belt.next ? `Ceinture ${belt.next.name} à ${num(belt.next.km)} km` : ''">
    <svg viewBox="0 0 64 34" aria-hidden="true">
      <path d="M2 12h60v8H2Z" :fill="belt.color" />
      <path d="M26 9h12v14H26Z" :fill="belt.color" stroke="rgba(0,0,0,.45)" />
      <path d="M28 22 18 33l7 1 7-11M36 22l10 11-7 1-7-11" :fill="belt.color" stroke="rgba(0,0,0,.35)" stroke-width=".7" />
    </svg>
    <span class="txt">
      <strong>Ceinture {{ belt.name }}</strong>
      <template v-if="belt.next">
        <span class="bar"><i :style="{ width: `${belt.next.progress}%` }" /></span>
        <small>{{ num(belt.next.left) }} km avant la {{ belt.next.name.split(',')[0] }}</small>
      </template>
    </span>
  </a>
</template>

<style scoped>
.belt { display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: 14px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.6); text-decoration: none; transition: border-color 0.2s; }
.belt:hover { border-color: var(--accent); }
svg { width: 46px; flex: none; filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.6)); }
.txt { display: flex; flex-direction: column; gap: 5px; min-width: 0; flex: 1; }
strong { font-weight: 500; font-size: 14px; white-space: nowrap; }
small { color: var(--ink-3); font-size: 12px; white-space: nowrap; }
.bar { height: 4px; border-radius: 4px; background: rgba(126, 203, 255, 0.14); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, var(--accent), var(--accent-2)); box-shadow: 0 0 10px var(--accent); }
@media (max-width: 1500px) { .belt { flex-direction: column; padding: 10px 6px; } .txt { display: none; } }
</style>
