<script setup>
// Le corps au fil du temps : journées en relief, constantes depuis le premier jour, sommeil.
import { onMounted, ref, shallowRef, watch } from 'vue'
import { dataVersion, load, usePage } from '../lib/api'
import PageState from '../ui/PageState.vue'
import FactsPanel from '../wellness/FactsPanel.vue'
import LandscapeHero from '../wellness/LandscapeHero.vue'
import MetricExplorer from '../wellness/MetricExplorer.vue'
import NightsPanel from '../wellness/NightsPanel.vue'
import SleepClock from '../wellness/SleepClock.vue'
import SleepMonths from '../wellness/SleepMonths.vue'
import TypicalDay from '../wellness/TypicalDay.vue'
import WeekdayGrid from '../wellness/WeekdayGrid.vue'
import { decode } from '../wellness/day'

const MIN_DAYS = 10 // en dessous, le relief n'a pas de sens
const { data, error } = usePage('sante')
const metric = ref('hr')
const land = shallowRef(null)
async function fetchLand() {
  const key = metric.value
  try {
    const answer = decode(await load(`paysage/${key}`))
    if (key === metric.value) land.value = { key, ...answer }
  } catch { /* le reste de la page s'affiche sans le relief */ }
}
onMounted(fetchLand)
watch([metric, dataVersion], fetchLand)
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page">
      <template v-if="land && land.dates.length >= MIN_DAYS">
        <LandscapeHero :key="`${land.dates.length} ${data.today}`" :health="data" :land="land" :metric="land.key" @metric="(m) => (metric = m)" />
        <TypicalDay class="span-8" :land="land" :metric="land.key" />
        <FactsPanel class="span-4" :facts="data.facts" />
      </template>
      <header class="section"><h2>Tes constantes</h2><p>Chaque mesure depuis le premier jour, et ce qu'elle raconte aujourd'hui.</p></header>
      <MetricExplorer :health="data" />
      <header class="section"><h2>Ton sommeil</h2><p>Le moment où tu progresses vraiment.</p></header>
      <SleepClock class="span-5" :health="data" />
      <NightsPanel v-if="data.nights.length" class="span-7" :nights="data.nights" />
      <SleepMonths class="span-7" :health="data" />
      <WeekdayGrid class="span-5" :health="data" />
    </div>
  </div>
</template>
