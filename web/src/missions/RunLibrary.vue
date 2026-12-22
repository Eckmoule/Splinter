<script setup>
// Toutes les sorties : recherche, filtres, tri ; un clic les ouvre sur la carte.
import { computed, ref, watch } from 'vue'
import { clock, dayCompact, num, pace, plural } from '../lib/format'
import Icon from '../ui/Icon.vue'
import Segmented from '../ui/Segmented.vue'
import Silhouette from './Silhouette.vue'

const props = defineProps({ runs: Array, selected: Number })
const PAGE = 24
const text = ref('')
const year = ref('')
const terrain = ref('')
const sort = ref('date')
const shown = ref(PAGE)
const over = ref(null)
const years = computed(() => [{ id: '', label: 'Toutes' }, ...[...new Set(props.runs.map((r) => r.date.slice(0, 4)))].map((y) => ({ id: y, label: y }))])
const TERRAINS = [{ id: '', label: 'Tous terrains' }, { id: 'plat', label: 'Plat' }, { id: 'vallonné', label: 'Vallonné' }, { id: 'montagne', label: 'Montagne' }]
const SORTS = { date: ['Plus récentes', (r) => r.start], km: ['Plus longues', (r) => r.km], d_plus: ['Plus de dénivelé', (r) => r.d_plus], load: ['Plus intenses', (r) => r.load ?? 0], pace_s: ['Plus rapides', (r) => -(r.pace_s ?? 9999)] }
const plain = (s) => s.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase()
const found = computed(() => {
  const words = plain(text.value).split(/\s+/).filter(Boolean)
  const key = SORTS[sort.value][1]
  return props.runs
    .filter((r) => (!year.value || r.date.startsWith(year.value)) && (!terrain.value || r.terrain === terrain.value))
    .filter((r) => { const t = plain(`${r.name} ${r.garmin_name ?? ''} ${r.place ?? ''}`); return words.every((w) => t.includes(w)) })
    .sort((a, b) => (key(a) < key(b) ? 1 : key(a) > key(b) ? -1 : 0))
})
const hikes = computed(() => found.value.filter((r) => !r.run).length)
watch([text, year, terrain, sort], () => (shown.value = PAGE))
</script>

<template>
  <div class="library">
    <div class="bar">
      <label class="find"><Icon name="recherche" :size="17" /><input v-model="text" class="search" type="search" placeholder="Chercher un nom, un lieu" aria-label="Chercher une sortie" /></label>
      <Segmented v-model="year" :options="years" label="Année" />
      <Segmented v-model="terrain" :options="TERRAINS" label="Terrain" />
      <select v-model="sort" class="search" aria-label="Trier"><option v-for="(s, k) in SORTS" :key="k" :value="k">{{ s[0] }}</option></select>
      <span class="small faint">{{ plural(found.length, 'sortie') }}<template v-if="hikes">, dont {{ plural(hikes, 'randonnée') }}</template></span>
    </div>
    <ul>
      <li v-for="r in found.slice(0, shown)" :key="r.id">
        <a :href="`#/missions/${r.id}`" :class="{ on: r.id === selected, race: r.race }" @pointerenter="over = r.id" @pointerleave="over = null">
          <Silhouette :thumb="r.thumb" :spin="over === r.id" />
          <span class="t"><b><Icon v-if="r.race" name="star" :size="13" />{{ r.name }}</b><span class="small faint">{{ dayCompact(r.date) }} · {{ clock(r.moving_s) }}<template v-if="r.pace_s"> · {{ pace(r.pace_s) }} /km</template></span>
            <span class="num">{{ num(r.km, 1) }} <small>km</small> {{ num(r.d_plus) }} <small>m D+</small></span></span>
        </a>
      </li>
    </ul>
    <p v-if="!found.length" class="muted none">Aucune sortie ne correspond.</p>
    <button v-if="found.length > shown" type="button" class="btn more" @click="shown += PAGE * 2">Afficher plus de sorties</button>
  </div>
</template>

<style scoped>
.library { grid-column: 1 / -1; display: flex; flex-direction: column; gap: 14px; }
.bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.find { position: relative; flex: 0 1 280px; } .find svg { position: absolute; left: 12px; top: 12px; color: var(--ink-3); } .find input { width: 100%; padding-left: 36px; }
select option { background: #0b1626; }
ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 10px; }
a { display: flex; align-items: center; gap: 14px; padding: 8px 14px 8px 10px; border-radius: 16px; border: 1px solid var(--line); background: rgba(8, 16, 28, 0.6); text-decoration: none; transition: border-color 0.2s, background 0.2s; }
a:hover { border-color: color-mix(in srgb, var(--accent) 55%, transparent); background: rgba(20, 30, 44, 0.72); } a.on { border-color: var(--accent); box-shadow: 0 0 26px -10px var(--accent); }
a > svg { width: 92px; flex: none; } .t { min-width: 0; display: flex; flex-direction: column; line-height: 1.4; }
b { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } b svg { color: var(--gold); fill: currentColor; margin-right: 5px; vertical-align: -1px; }
small { color: var(--ink-3); font-size: 12px; margin-right: 5px; } .more { align-self: center; } .none { text-align: center; padding: 20px; }
@media (max-width: 860px) { .find { flex: 1 1 100%; } ul { grid-template-columns: minmax(0, 1fr); } .more { margin-bottom: 8px; } }
</style>
