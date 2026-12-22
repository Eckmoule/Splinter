<script setup>
// Records : chronos avec leur histoire (chaque amélioration est un point), puis les plus grandes sorties.
import { computed } from 'vue'
import { clock, day, dayCompact, daysBetween, num, pace } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'

const props = defineProps({ records: Object, since: String, today: String })
const W = 220
const H = 44
const ICON = { 'Plus longue sortie': 'route', 'Plus gros dénivelé': 'mont', 'Plus long effort': 'temps', 'Point le plus haut': 'sommet', 'Plus grosse semaine': 'feu', 'Plus gros mois': 'feu', 'Record de pas en un jour': 'pas' }
/** Escalier des améliorations successives, du premier chrono à aujourd'hui. */
const stairs = computed(() => props.records.times.map((t) => {
  const span = Math.max(1, daysBetween(props.since, props.today))
  const [hi, lo] = [t.first_s, t.s]
  const x = (d) => 4 + (daysBetween(props.since, d) / span) * (W - 8)
  const y = (s) => (hi === lo ? H / 2 : 6 + ((hi - s) / (hi - lo)) * (H - 14))
  const dots = t.steps.map((s) => ({ ...s, x: x(s.date), y: y(s.s) }))
  let d = ''
  dots.forEach((p, i) => { d += i ? `H${p.x.toFixed(1)}V${p.y.toFixed(1)}` : `M${p.x.toFixed(1)} ${p.y.toFixed(1)}` })
  return { dots, path: `${d}H${W - 4}` }
}))
const period = (b) => (b.label === 'Plus gros mois' ? dayCompact(b.date).split(' ').slice(1).join(' ') : b.label === 'Plus grosse semaine' ? `semaine du ${dayCompact(b.date)}` : day(b.date))
</script>

<template>
  <HudPanel title="Records" subtitle="Meilleurs temps hors montagne, avec chaque amélioration depuis le début">
    <div class="times">
      <a v-for="(t, i) in records.times" :key="t.label" :href="`#/missions/${t.id}`">
        <span class="muted">{{ t.label }}</span>
        <strong class="num">{{ clock(t.s) }}</strong>
        <span class="small faint num">{{ pace(t.pace_s) }} /km · {{ dayCompact(t.date) }}</span>
        <svg :viewBox="`0 0 ${W} ${H}`" aria-hidden="true">
          <path :d="stairs[i].path" fill="none" stroke="var(--accent-2)" stroke-opacity=".55" stroke-width="1.5" />
          <circle v-for="(p, k) in stairs[i].dots" :key="k" :cx="p.x" :cy="p.y" :r="k === stairs[i].dots.length - 1 ? 4.5 : 2.6" :fill="k === stairs[i].dots.length - 1 ? 'var(--gold)' : 'var(--accent-2)'"><title>{{ clock(p.s) }} le {{ day(p.date) }}</title></circle>
        </svg>
        <span class="small up num">{{ t.gain_s ? `−${clock(t.gain_s)} depuis le premier` : 'premier chrono' }}</span>
      </a>
    </div>
    <div class="big">
      <component :is="b.id ? 'a' : 'div'" v-for="b in records.big" :key="b.label" :href="b.id ? `#/missions/${b.id}` : undefined">
        <Icon :name="ICON[b.label] ?? 'star'" :size="22" />
        <span class="small muted">{{ b.label }}</span>
        <b class="num">{{ num(b.value, 1) }} <small>{{ b.unit }}</small></b>
        <span class="small faint">{{ b.name ?? period(b) }}</span>
      </component>
    </div>
  </HudPanel>
</template>

<style scoped>
.times { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
a { text-decoration: none; }
.times a { display: flex; flex-direction: column; gap: 2px; padding: 14px 16px; border-radius: 14px; background: rgba(126, 203, 255, 0.045); border: 1px solid transparent; transition: border-color 0.2s, background 0.2s; }
a:hover { border-color: var(--line-2); background: rgba(126, 203, 255, 0.09); }
strong { font-size: 34px; font-weight: 500; line-height: 1.1; color: var(--gold); text-shadow: 0 0 24px color-mix(in srgb, var(--gold) 40%, transparent); }
svg { overflow: visible; } .times svg { width: 100%; margin: 6px 0 2px; }
.big { display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 12px; border-top: 1px solid var(--line); padding-top: 16px; }
.big > * { display: grid; grid-template-columns: 30px 1fr; gap: 0 6px; padding: 8px; border-radius: 12px; border: 1px solid transparent; }
.big svg { color: var(--accent); grid-row: span 3; margin-top: 2px; } .big b { font-size: 23px; font-weight: 500; line-height: 1.2; } small { font-size: 13px; color: var(--ink-3); font-weight: 400; }
</style>
