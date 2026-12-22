<script setup>
// « La cité des jours » : toutes les journées depuis le début, en anneaux d'une année.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { load } from '../lib/api'
import { MONTHS, addDays, day, daysBetween, num } from '../lib/format'
import { onceVisible } from '../lib/motion'
import { go } from '../lib/router'
import { skylineScene } from '../scenes/skyline'
import HudPanel from '../ui/HudPanel.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ runs: Array })
const wellness = ref(null)
const el = ref(null)
const monthEls = ref([])
const picked = ref(null)
const year = ref('all')

const days = computed(() => {
  if (!wellness.value) return []
  const { start, n, series } = wellness.value
  const first = +start.slice(0, 4)
  const byDate = new Map()
  for (const r of props.runs) {
    const add = (date, part) => {
      const d = byDate.get(date) ?? { km: 0, d_plus: 0, longest: 0 }
      const main = r.km >= d.longest
      byDate.set(date, { km: d.km + part * r.km, d_plus: d.d_plus + part * (r.d_plus ?? 0), id: main ? r.id : d.id, name: main ? r.name : d.name, longest: Math.max(r.km, d.longest), race: d.race || r.race })
    }
    add(r.date, 1)
    if (r.until > r.date) add(r.until, 0) // course de nuit : le lendemain s'illumine aussi, sans compter les km deux fois
  }
  const max = Math.max(...series.active_kcal.filter((v) => v != null))
  return Array.from({ length: n }, (_, i) => {
    const date = addDays(start, i)
    const run = byDate.get(date)
    const kcal = series.active_kcal[i]
    return { date, kcal, steps: series.steps[i], run: run ? 1 : 0, race: !!run?.race, info: run, ring: +date.slice(0, 4) - first, angle: daysBetween(`${date.slice(0, 4)}-01-01`, date) / 366, v: ((kcal ?? 0) / max) ** 0.85 }
  })
})
const years = computed(() => [...new Set(days.value.map((d) => d.date.slice(0, 4)))])
const choices = computed(() => [{ id: 'all', label: 'Tout' }, ...years.value.map((y) => ({ id: y, label: y }))])
const shown = computed(() => (picked.value == null ? null : days.value[picked.value]))

let scene = null
let stop = () => {}
onMounted(async () => {
  try { wellness.value = await load('sante') } catch { return }
  stop = onceVisible(el.value, () => {
    scene = skylineScene(el.value, { days: days.value, rings: years.value.length, onPick: (i) => (picked.value = i) })
    scene.months(monthEls.value)
    scene.grow()
  }, 0.1)
})
onBeforeUnmount(() => { stop(); scene?.dispose() })
watch(year, (y) => scene?.focus(y === 'all' ? null : years.value.indexOf(y)))
const open = () => { if (shown.value?.info && !scene.dragged) go(`missions/${shown.value.info.id}`) }
</script>

<template>
  <HudPanel title="La cité des jours" subtitle="Une tour par journée, un anneau par année. Hauteur : énergie dépensée en activité" flush>
    <template #actions><Segmented v-model="year" :options="choices" label="Année mise en avant" /></template>
    <div ref="el" class="stage" :class="{ link: shown?.info }" role="img" aria-label="Énergie dépensée chaque jour depuis le début" @click="open">
      <span v-for="m in MONTHS" :key="m" ref="monthEls" class="month small">{{ m }}</span>
    </div>
    <div class="foot">
      <ul class="small"><li><i style="--c: #2c8cff" />Journée sans course</li><li><i style="--c: #ff7a6a" />Jour de course à pied</li><li><i style="--c: #ffe08a" />Compétition</li></ul>
      <p v-if="shown" class="info num"><b>{{ day(shown.date) }}</b> · {{ num(shown.kcal) }} kcal · {{ num(shown.steps) }} pas<template v-if="shown.info"><br>{{ shown.info.name }}<template v-if="shown.info.km"> · {{ num(shown.info.km, 1) }} km · {{ num(shown.info.d_plus) }} m D+</template><template v-else> (arrivée après minuit)</template></template></p>
      <p v-else class="small faint info">Survole une tour ; fais glisser pour tourner autour.</p>
    </div>
  </HudPanel>
</template>

<style scoped>
.stage { position: relative; height: clamp(460px, 56vh, 700px); touch-action: pan-y; cursor: grab; }
.stage.link { cursor: pointer; }
.month { position: absolute; left: 0; top: 0; color: var(--ink-2); pointer-events: none; text-shadow: 0 1px 6px #000; }
.foot { position: absolute; left: 20px; right: 20px; bottom: 16px; display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; pointer-events: none; }
ul { list-style: none; margin: 0; padding: 0; display: flex; gap: 4px 16px; flex-wrap: wrap; color: var(--ink-2); }
i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 7px; background: var(--c); box-shadow: 0 0 10px var(--c); }
.info { text-align: right; } .info b { font-weight: 500; }
@media (max-width: 860px) { .stage { height: 400px; } .foot { position: static; flex-direction: column; align-items: flex-start; padding: 0 18px 16px; } .info { text-align: left; min-height: 3em; } }
</style>
