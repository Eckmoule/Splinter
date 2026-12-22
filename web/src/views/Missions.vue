<script setup>
// Les courses en relief : carte 3D de la sortie choisie, sorties sur le même parcours, détail, toutes les sorties.
import { computed, ref, shallowRef, watch } from 'vue'
import { usePage } from '../lib/api'
import RaceStrip from '../missions/RaceStrip.vue'
import RouteCompare from '../missions/RouteCompare.vue'
import RunDetails from '../missions/RunDetails.vue'
import RunHero from '../missions/RunHero.vue'
import RunLibrary from '../missions/RunLibrary.vue'
import PageState from '../ui/PageState.vue'

const props = defineProps({ param: String }) // identifiant de la sortie ; sans lui, la dernière course
const { data, error } = usePage('missions')
const detail = shallowRef(null)
const races = computed(() => data.value.runs.filter((r) => r.race))
const run = computed(() => data.value.runs.find((r) => String(r.id) === props.param) ?? races.value[0] ?? data.value.runs[0])
watch(() => props.param, (p) => { if (p) window.scrollTo({ top: 0, behavior: 'smooth' }) })

// sorties du même parcours rejouées en parallèle : par défaut la plus récente et le record du parcours
const picked = ref([])
const route = computed(() => detail.value?.route ?? null)
const ghosts = computed(() => (route.value?.runs ?? []).filter((r) => picked.value.includes(r.id)))
watch(() => detail.value?.id, () => {
  const r = route.value
  picked.value = r ? [...new Set([r.runs[0]?.id, r.runs.some((x) => x.id === r.record.id) ? r.record.id : null])].filter(Boolean) : []
})
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else-if="run" class="page">
      <RunHero :run="run" :ghosts="ghosts" @detail="(d) => (detail = d)" />
      <RaceStrip v-if="races.length" :races="races" :selected="run.id" />
      <RouteCompare v-if="route && detail.id === run.id" v-model="picked" :route="route" />
      <RunDetails v-if="detail" :key="detail.id" :run="detail" />
      <header class="section"><h2>Toutes tes sorties</h2><p>Chaque silhouette est le vrai tracé, avec son relief.</p></header>
      <RunLibrary :runs="data.runs" :selected="run.id" />
    </div>
  </div>
</template>
