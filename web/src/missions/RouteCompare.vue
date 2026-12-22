<script setup>
// Sur le même parcours : les autres sorties sur ce tracé, la FC dans chaque montée (ou chaque tiers), et celles à rejouer en parallèle.
import { computed } from 'vue'
import { clock, day, fixed, num, signed } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import { GHOST_COLORS, MAX_GHOSTS } from './ghosts'

const props = defineProps({ route: Object, modelValue: Array })
const emit = defineEmits(['update:modelValue'])
const climbs = computed(() => props.route.sections[0]?.kind === 'climb')
const heads = computed(() => props.route.sections.map((c, k) => climbs.value
  ? { title: `Montée ${k + 1}`, note: `km ${fixed(c.from_m / 1000, 1)} → ${fixed(c.to_m / 1000, 1)} · +${num(c.gain)} m` }
  : { title: ['Début', 'Milieu', 'Fin'][k], note: `km ${fixed(c.from_m / 1000, 1)} → ${fixed(c.to_m / 1000, 1)}` }))
const chosen = computed(() => props.route.runs.filter((r) => props.modelValue.includes(r.id)).map((r) => r.id))
const color = (id) => GHOST_COLORS[chosen.value.indexOf(id)]
const full = computed(() => chosen.value.length >= MAX_GHOSTS)
function toggle(id) {
  const on = props.modelValue.includes(id)
  if (!on && full.value) return
  emit('update:modelValue', on ? props.modelValue.filter((x) => x !== id) : [...props.modelValue, id])
}
/** Écart de FC avec cette sortie, sur un tronçon : moins de battements pour le même tronçon, c'est un cœur plus économe. */
const gap = (v, mine) => {
  if (v == null || mine == null) return null
  const d = v - mine
  return { text: d ? signed(d) : '=', tone: Math.abs(d) < 2 ? 'faint' : d > 0 ? 'watch' : 'up' }
}
const diff = (v, k) => gap(v, props.route.me.hr[k])
const record = computed(() => props.route.record)
</script>

<template>
  <HudPanel class="span-12" title="Sur le même parcours" :subtitle="`${route.runs.length} autre${route.runs.length > 1 ? 's' : ''} sortie${route.runs.length > 1 ? 's' : ''} sur ce tracé, ou presque. Coche celles à rejouer en même temps que toi (${MAX_GHOSTS} au plus), puis lance le survol.`">
    <template #actions>
      <InfoTip label="Comment les sorties sont retrouvées">Départ et arrivée à moins de 400 m, distance à 12 % près, et des tracés qui restent en moyenne à moins de 120 m l'un de l'autre. Les plus récentes d'abord (12 au plus). Pendant le survol, chaque sortie cochée avance au même temps de course que toi : un point de couleur sur la carte, et l'écart en mètres à droite.</InfoTip>
    </template>
    <p class="record small muted">
      Record du parcours : <b class="num">{{ clock(record.elapsed_s) }}</b>, le {{ day(record.date) }}<template v-if="record.id === route.me.id"> (cette sortie)</template>.
      <span class="faint">{{ climbs ? 'FC moyenne dans chaque montée' : 'Parcours sans vraie montée : FC moyenne sur chaque tiers' }}, et l'écart avec cette sortie.</span>
    </p>
    <div class="table" role="table" aria-label="Sorties sur le même parcours" :style="{ '--n': route.sections.length + 1 }">
      <div class="row head" role="row">
        <span role="columnheader">Sortie</span><span role="columnheader">FC moyenne</span>
        <span v-for="h in heads" :key="h.title" role="columnheader">{{ h.title }}<small class="faint">{{ h.note }}</small></span>
      </div>
      <div class="row me" role="row">
        <span role="cell" class="who"><i class="dot me" /><b>Cette sortie</b><small class="faint">{{ day(route.me.date) }}</small></span>
        <span role="cell" class="num"><b>{{ route.me.avg_hr ? num(route.me.avg_hr) : '–' }}</b> <small>bpm</small></span>
        <span v-for="(v, k) in route.me.hr" :key="k" role="cell" class="num"><b>{{ v ?? '–' }}</b></span>
      </div>
      <label v-for="r in route.runs" :key="r.id" class="row" role="row" :class="{ on: modelValue.includes(r.id), off: !modelValue.includes(r.id) && full }">
        <span role="cell" class="who">
          <input type="checkbox" :checked="modelValue.includes(r.id)" :disabled="!modelValue.includes(r.id) && full" @change="toggle(r.id)" />
          <i class="dot" :style="{ '--g': color(r.id) ?? 'transparent' }" />
          <b>{{ day(r.date) }}</b>
          <small class="faint">{{ fixed(r.km, 1) }} km<template v-if="r.id === record.id"> · <em>record</em></template></small>
        </span>
        <span role="cell" class="num"><b>{{ r.avg_hr ? num(r.avg_hr) : '–' }}</b> <small>bpm</small> <em v-if="gap(r.avg_hr, route.me.avg_hr)" :class="gap(r.avg_hr, route.me.avg_hr).tone">{{ gap(r.avg_hr, route.me.avg_hr).text }}</em></span>
        <span v-for="(v, k) in r.hr" :key="k" role="cell" class="num"><b>{{ v ?? '–' }}</b> <em v-if="diff(v, k)" :class="diff(v, k).tone">{{ diff(v, k).text }}</em></span>
      </label>
    </div>
  </HudPanel>
</template>

<style scoped>
.record b { font-weight: 500; color: var(--gold); }
.table { display: flex; flex-direction: column; margin-top: 6px; }
.row { display: grid; grid-template-columns: minmax(220px, 1.4fr) repeat(var(--n), minmax(0, 1fr)); align-items: center; gap: 12px; padding: 8px 6px; border-top: 1px solid var(--line); font-size: 14px; }
.row.head { border-top: 0; color: var(--ink-3); font-size: 12.5px; align-items: end; }
.row.head span { display: flex; flex-direction: column; line-height: 1.25; }
.row.head small { font-size: 11.5px; }
label.row { cursor: pointer; border-radius: 10px; transition: background 0.2s; }
label.row:hover { background: rgba(126, 203, 255, 0.05); }
.row.on { background: rgba(126, 203, 255, 0.06); }
.row.off { opacity: 0.55; cursor: default; }
.row.me { background: linear-gradient(90deg, rgba(255, 255, 255, 0.06), transparent); border-radius: 10px; }
.who { display: flex; align-items: center; gap: 9px; min-width: 0; flex-wrap: wrap; }
.who b { font-weight: 500; white-space: nowrap; }
.who small { white-space: nowrap; } .who em { font-style: normal; color: var(--gold); }
input { accent-color: var(--accent); width: 16px; height: 16px; margin: 0; }
.dot { width: 10px; height: 10px; border-radius: 50%; background: var(--g); box-shadow: 0 0 10px var(--g); flex: none; }
.dot.me { background: #fff; box-shadow: 0 0 10px var(--accent); }
.num b { font-weight: 500; } .num small { color: var(--ink-3); } .num em { font-style: normal; font-size: 12.5px; margin-left: 4px; }
@media (max-width: 860px) {
  .row { grid-template-columns: minmax(0, 1fr) auto; grid-auto-flow: row; gap: 4px 12px; }
  .row > span:nth-child(n + 3) { display: none; }
}
</style>
