<script setup>
// Paliers de niveau : ton niveau du jour te place sur l'échelle ; ton record débloque un personnage pour toujours.
import { computed } from 'vue'
import { day, num, signed } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import TierIcon from '../ui/TierIcon.vue'

const props = defineProps({ tiers: Object })
const today = computed(() => props.tiers.all[props.tiers.today])
const earned = computed(() => props.tiers.all[props.tiers.earned])
const climb = computed(() => props.tiers.climb && props.tiers.all[props.tiers.climb.index])
const next = computed(() => props.tiers.next && props.tiers.all[props.tiers.next.index])
const GROUPS = [['mortels', 'Mortels'], ['heros', 'Héros'], ['dieux', 'Dieux'], ['titans', 'Titans']]
const groups = computed(() => GROUPS.map(([key, label]) => ({ key, label, tiers: props.tiers.all.map((t, i) => ({ ...t, i })).filter((t) => t.group === key) })))
const where = (level) => `${Math.min(100, (100 * level) / props.tiers.all.at(-1).level)}%`
</script>

<template>
  <HudPanel title="Paliers" subtitle="Ton niveau du jour te place, ton record débloque pour toujours" :delay="60">
    <template #actions>
      <InfoTip label="Comment ça marche">Un palier tous les 10 points de niveau, de 0 à 120 (et le niveau n'a pas de plafond). Le palier du jour suit ton niveau actuel : il monte et redescend avec ta forme. Ton record, lui, débloque un palier pour toujours, même si ton niveau redescend ensuite. Zeus, à 100, veut dire tous tes records d'entraînement égalés en même temps ; les Titans, au-delà.</InfoTip>
    </template>
    <div class="top">
      <div class="hero" :style="{ '--c': today.color }">
        <TierIcon :tier="today" :size="96" />
        <div>
          <span class="eyebrow">Aujourd'hui · {{ GROUPS.find((g) => g[0] === today.group)[1] }} · niveau {{ num(tiers.level, 1) }}</span>
          <h3>{{ today.name }}</h3>
          <p class="muted">{{ today.text }}</p>
          <p v-if="climb" class="small faint">Prochain : <b :style="{ color: climb.color }">{{ climb.name }}</b> à {{ climb.level }}, encore {{ num(tiers.climb.gap, 1) }} point{{ tiers.climb.gap >= 2 ? 's' : '' }}.</p>
        </div>
      </div>
      <div class="best" :style="{ '--c': earned.color }" :title="earned.text">
        <span class="eyebrow">Ton record</span>
        <TierIcon :tier="earned" :size="52" />
        <b>{{ earned.name }}</b>
        <small class="faint">{{ num(tiers.record.level, 1) }} le {{ day(tiers.record.date) }}</small>
        <small v-if="next" class="faint">puis <span :style="{ color: next.color }">{{ next.name }}</span> à {{ next.level }} ({{ signed(tiers.next.from_record, 1) }})</small>
      </div>
    </div>
    <div class="ladder" role="list" aria-label="Les treize paliers">
      <div v-for="g in groups" :key="g.key" class="group">
        <span class="label small faint">{{ g.label }}</span>
        <div class="row">
          <span v-for="t in g.tiers" :key="t.key" role="listitem" class="step" :class="{ on: t.i <= tiers.earned, now: t.i === tiers.today }" :style="{ '--c': t.color }" :title="`${t.name} (${t.level}) : ${t.text}`">
            <TierIcon :tier="t" :size="40" :locked="t.i > tiers.earned" />
            <small>{{ t.name }}</small>
          </span>
        </div>
      </div>
      <div class="track">
        <i class="fill" :style="{ width: where(tiers.record.level) }" />
        <b class="mark record" :style="{ left: where(tiers.record.level) }" :title="`Record : ${num(tiers.record.level, 1)}`" />
        <b class="mark today" :style="{ left: where(tiers.level) }" :title="`Aujourd'hui : ${num(tiers.level, 1)}`" />
      </div>
      <p class="legend small faint"><span><i class="dot record" />record {{ num(tiers.record.level, 1) }}</span><span><i class="dot today" />aujourd'hui {{ num(tiers.level, 1) }}</span><span>0 → 120</span></p>
    </div>
  </HudPanel>
</template>

<style scoped>
.top { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
.hero { display: flex; align-items: center; gap: 20px; flex: 1; min-width: 260px; }
.hero p b { font-weight: 500; }
.best { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 10px 16px; border-radius: var(--radius); border: 1px solid color-mix(in srgb, var(--c) 35%, transparent); background: color-mix(in srgb, var(--c) 6%, transparent); text-align: center; cursor: help; }
.best b { font-size: 18px; font-weight: 500; color: var(--c); }
.best small { font-size: 12px; }
.step.now small { color: var(--c); font-weight: 600; }
.step.now :deep(.tier) { box-shadow: 0 0 0 2px var(--c), 0 0 18px var(--c); border-radius: 50%; }
.hero h3 { margin: 2px 0 4px; font-size: 34px; font-weight: 600; color: var(--c); text-shadow: 0 0 24px color-mix(in srgb, var(--c) 45%, transparent); }
.hero p { margin: 0 0 4px; }
.ladder { display: flex; flex-direction: column; gap: 10px; margin-top: 6px; }
.group { display: grid; grid-template-columns: 58px minmax(0, 1fr); align-items: center; gap: 10px; }
.row { display: flex; gap: 6px; flex-wrap: wrap; }
.step { display: flex; flex-direction: column; align-items: center; gap: 3px; width: 72px; cursor: help; }
.step small { font-size: 11.5px; color: var(--ink-3); white-space: nowrap; }
.step.on small { color: var(--ink-2); }
.track { position: relative; height: 6px; border-radius: 6px; background: rgba(126, 203, 255, 0.12); margin-top: 8px; }
.fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: inherit; background: linear-gradient(90deg, #8a95a6, #4c9dff 33%, #35f0b8 50%, #ff8a4a 66%, #ffd56a 80%, #a488ff 92%, #d68cff); box-shadow: 0 0 12px rgba(255, 213, 106, 0.4); }
.mark { position: absolute; top: 50%; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%; border: 3px solid #08131f; }
.mark.record, .dot.record { background: var(--gold); box-shadow: 0 0 0 2px var(--gold), 0 0 14px var(--gold); }
.mark.today, .dot.today { background: #fff; box-shadow: 0 0 0 2px #fff, 0 0 12px var(--mint); }
.legend { display: flex; gap: 6px 16px; flex-wrap: wrap; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; vertical-align: middle; }
@media (max-width: 860px) { .hero { flex-direction: column; align-items: flex-start; min-width: 0; } .best { width: 100%; } .group { grid-template-columns: minmax(0, 1fr); } .step { width: 64px; } }
</style>
