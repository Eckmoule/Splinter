<script setup>
// Palier du jour (selon le niveau actuel) et prochain palier, dans la barre de navigation ; le record en infobulle.
import { computed, onMounted, ref, watch } from 'vue'
import { dataVersion, load } from '../lib/api'
import { num } from '../lib/format'
import TierIcon from '../ui/TierIcon.vue'

const tiers = ref(null)
const read = async () => { try { tiers.value = (await load('odyssee')).tiers } catch { tiers.value = null } }
onMounted(read)
watch(dataVersion, read)
const today = computed(() => tiers.value?.all[tiers.value.today])
const earned = computed(() => tiers.value?.all[tiers.value.earned])
const next = computed(() => tiers.value?.climb && tiers.value.all[tiers.value.climb.index])
const progress = computed(() => {
  if (!next.value) return 100
  const from = today.value.level
  return Math.max(4, Math.min(100, (100 * (tiers.value.level - from)) / (next.value.level - from)))
})
</script>

<template>
  <a v-if="today" class="badge" href="#/odyssee" :title="`Palier du jour : ${today.name} (niveau ${num(tiers.level, 1)})${next ? ` · ${next.name} à ${next.level}` : ''} · record : ${earned.name} (${num(tiers.record.level, 1)})`">
    <TierIcon :tier="today" :size="42" />
    <span class="txt">
      <strong :style="{ color: today.color }">{{ today.name }}</strong>
      <template v-if="next">
        <span class="bar"><i :style="{ width: `${progress}%`, background: next.color }" /></span>
        <small>{{ next.name }} à {{ next.level }}</small>
      </template>
      <small v-else>Sommet atteint</small>
    </span>
  </a>
</template>

<style scoped>
.badge { display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: 14px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.6); text-decoration: none; transition: border-color 0.2s; }
.badge:hover { border-color: var(--line-2); }
.txt { display: flex; flex-direction: column; gap: 5px; min-width: 0; flex: 1; }
strong { font-weight: 500; font-size: 15px; white-space: nowrap; }
small { color: var(--ink-3); font-size: 12px; white-space: nowrap; }
.bar { height: 4px; border-radius: 4px; background: rgba(126, 203, 255, 0.14); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: inherit; box-shadow: 0 0 10px currentColor; }
@media (max-width: 1500px) { .badge { flex-direction: column; padding: 10px 6px; } .txt { display: none; } }
</style>
