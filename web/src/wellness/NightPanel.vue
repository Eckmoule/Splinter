<script setup>
// La dernière nuit : durée, score, phases minute par minute, comparées à ta normale.
import { computed } from 'vue'
import { dayShort, duration, hour, num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import Hypnogram from '../ui/Hypnogram.vue'

const props = defineProps({ night: Object, today: String })
const stages = computed(() => {
  const { night: n } = props
  return [
    { k: 'Profond', v: n.deep_s, usual: n.normal.deep_s, c: '#8a5cff' }, { k: 'Léger', v: n.light_s, c: '#6f9dff' },
    { k: 'Paradoxal', v: n.rem_s, usual: n.normal.rem_s, c: '#ff6aa2' }, { k: 'Éveil', v: n.awake_s, c: '#ffd56a' },
  ]
})
const diff = computed(() => (props.night.normal.sleep_s ? Math.round((props.night.sleep_s - props.night.normal.sleep_s) / 60) : null))
</script>

<template>
  <HudPanel title="Dernière nuit" :subtitle="`${night.date === today ? '' : `${dayShort(night.date)} · `}${hour(night.bed_min)} → ${hour(night.wake_min)}`" domain="recup">
    <template #actions><span class="score num" :title="night.normal.sleep_score != null ? `Score de sommeil Garmin ; ta normale : ${num(night.normal.sleep_score)}` : 'Score de sommeil Garmin'">{{ num(night.sleep_score) }}<small>/100</small></span></template>
    <div class="big">
      <strong>{{ duration(night.sleep_s) }}</strong>
      <span v-if="diff != null" class="small" :class="diff >= 0 ? 'up' : 'watch'">{{ diff >= 0 ? '+' : '−' }}{{ duration(Math.abs(diff) * 60) }} vs ta normale</span>
    </div>
    <Hypnogram v-if="night.detail" :night="night.detail" :height="130" />
    <ul>
      <li v-for="s in stages" :key="s.k" :title="s.usual ? `Ta normale : ${duration(s.usual)}` : undefined">
        <i :style="{ background: s.c, boxShadow: `0 0 8px ${s.c}` }" /><span class="muted">{{ s.k }}</span><b class="num">{{ duration(s.v) }}</b>
      </li>
    </ul>
  </HudPanel>
</template>

<style scoped>
.big { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; } strong { font-size: 40px; font-weight: 500; line-height: 1; }
.score { font-size: 24px; color: var(--violet); text-shadow: 0 0 18px var(--violet); } small { font-size: 12px; color: var(--ink-3); }
ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px 22px; font-size: 14px; white-space: nowrap; }
li { display: flex; align-items: center; gap: 7px; min-width: 0; } li b { margin-left: auto; font-weight: 500; } i { width: 8px; height: 8px; flex: none; border-radius: 3px; }
@media (min-width: 861px) and (max-width: 1280px) { ul { grid-template-columns: repeat(4, 1fr); } }
</style>
