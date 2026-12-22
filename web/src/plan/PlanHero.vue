<script setup>
// En-tête du plan : où tu en es, séances cochées, temps de course, frise des semaines et cibles.
import { computed } from 'vue'
import { day, num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import RingGauge from '../ui/RingGauge.vue'
import { KIND_COLORS, mins, range } from './meta'

const props = defineProps({ plan: Object })
const p = computed(() => props.plan)
const t = computed(() => p.value.totals)
const where = computed(() => {
  if (p.value.days_to_start > 0) return `Début du plan dans ${p.value.days_to_start} jour${p.value.days_to_start > 1 ? 's' : ''}, le ${day(p.value.start)}`
  if (p.value.current) return `Semaine ${p.value.current} sur ${p.value.weeks.length}`
  return 'Plan terminé'
})
const ratio = (w) => (w.end < p.value.today ? Math.min(1, w.done_min / Math.max(1, w.planned_min)) : w.start <= p.value.today ? Math.min(1, w.done_min / Math.max(1, w.planned_min)) : 0)
const jump = (n) => document.getElementById(`semaine-${n}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
</script>

<template>
  <HudPanel class="hero" live>
    <div class="top">
      <div class="title">
        <span class="eyebrow">{{ where }}</span>
        <h2 class="grad">{{ p.title }}</h2>
        <p class="muted">{{ p.intro }}</p>
      </div>
      <div class="progress">
        <RingGauge :value="(100 * t.done) / Math.max(1, t.sessions)" :size="132" :thick="11" label="Séances faites">
          <div class="ring"><b class="num">{{ t.done }}</b><small class="faint">sur {{ t.sessions }}</small></div>
        </RingGauge>
        <dl class="facts">
          <div><dt class="faint small">Séances faites</dt><dd class="num">{{ t.done }} <small class="faint">/ {{ t.sessions }}</small></dd></div>
          <div><dt class="faint small">Course faite à ce jour</dt><dd class="num">{{ mins(t.done_min) }} <small class="faint">/ {{ mins(t.planned_to_date) }}</small></dd></div>
          <div v-if="t.past"><dt class="faint small">Manquées</dt><dd class="num" :class="{ watch: t.missed }">{{ num(t.missed) }}</dd></div>
        </dl>
      </div>
    </div>

    <ol class="frieze" aria-label="Les semaines du plan">
      <li v-for="w in p.weeks" :key="w.n" :class="{ now: w.n === p.current, past: w.end < p.today }" :style="{ '--k': KIND_COLORS[w.kind] ?? KIND_COLORS.normal }">
        <button type="button" :title="`Semaine ${w.n} · ${range(w.start, w.end)}${w.label ? ` · ${w.label}` : ''} · ${mins(w.planned_min)} de course prévues`" @click="jump(w.n)">
          <i class="track"><i class="fill" :style="{ width: `${ratio(w) * 100}%` }" /></i>
          <span class="small">S{{ w.n }}</span>
        </button>
      </li>
    </ol>
    <p class="legend small faint">
      <span v-for="(label, kind) in p.kinds" :key="kind"><i :style="{ background: KIND_COLORS[kind] }" />{{ label }}</span>
    </p>

    <ul v-if="p.targets.length" class="targets">
      <li v-for="x in p.targets" :key="x.label"><b>{{ x.value }}</b><span class="small muted">{{ x.label }}</span></li>
    </ul>
  </HudPanel>
</template>

<style scoped>
.hero { gap: 18px; }
.top { display: flex; justify-content: space-between; align-items: center; gap: 24px; flex-wrap: wrap; }
.title { display: flex; flex-direction: column; gap: 6px; min-width: 0; flex: 1 1 320px; }
.title h2 { font-size: 40px; font-weight: 600; line-height: 1.05; font-stretch: 112%; }
.progress { display: flex; align-items: center; gap: 22px; }
.ring { display: flex; flex-direction: column; align-items: center; line-height: 1.05; }
.ring b { font-size: 34px; font-weight: 600; }
.facts { margin: 0; display: grid; gap: 8px; }
.facts dd { margin: 0; font-size: 20px; font-weight: 500; }
.frieze { list-style: none; margin: 0; padding: 0; display: flex; gap: 6px; }
.frieze li { flex: 1; min-width: 0; }
.frieze button { width: 100%; display: flex; flex-direction: column; gap: 6px; align-items: center; border: 0; background: none; padding: 0; color: var(--ink-3); }
.track { display: block; width: 100%; height: 10px; border-radius: 6px; background: color-mix(in srgb, var(--k) 16%, transparent); border: 1px solid color-mix(in srgb, var(--k) 40%, transparent); overflow: hidden; }
.fill { display: block; height: 100%; background: var(--k); box-shadow: 0 0 10px var(--k); }
.now .track { outline: 2px solid var(--accent); outline-offset: 2px; }
.now span { color: var(--ink); font-weight: 600; }
.frieze button:hover span { color: var(--ink); }
.legend { display: flex; gap: 6px 18px; flex-wrap: wrap; margin-top: -8px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 7px; vertical-align: -1px; }
.targets { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 10px; }
.targets li { display: flex; flex-direction: column; gap: 3px; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.5); }
.targets b { font-size: 18px; font-weight: 500; }
@media (max-width: 860px) { .title h2 { font-size: 28px; } .progress { width: 100%; justify-content: space-between; } .frieze { gap: 3px; } .frieze span { font-size: 10.5px; } }
</style>
