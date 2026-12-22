<script setup>
// Les courses en relief : carte 3D de la sortie choisie, détail, prochaines missions, toutes les sorties.
import { computed, shallowRef, watch } from 'vue'
import { usePage } from '../lib/api'
import GoalTrack from '../missions/GoalTrack.vue'
import RaceStrip from '../missions/RaceStrip.vue'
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
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else-if="run" class="page">
      <RunHero :run="run" @detail="(d) => (detail = d)" />
      <RaceStrip v-if="races.length" :races="races" :selected="run.id" />
      <RunDetails v-if="detail" :key="detail.id" :run="detail" />
      <header class="section"><h2>À venir</h2><p>Tes objectifs, modifiables à tout moment.</p></header>
      <GoalTrack class="span-12" :missions="data.missions" :today="data.today" />
      <header class="section"><h2>Toutes tes sorties</h2><p>Chaque silhouette est le vrai tracé, avec son relief.</p></header>
      <RunLibrary :runs="data.runs" :selected="run.id" />
    </div>
  </div>
</template>
