<script setup>
// Le corps au fil du temps : météo intérieure, constantes, sentinelle, énergie, activité, sommeil, constats, relief 24 h.
import { onMounted, ref, shallowRef, watch } from 'vue'
import { dataVersion, load, usePage } from '../lib/api'
import PageState from '../ui/PageState.vue'
import ActivityRing from '../wellness/ActivityRing.vue'
import BioClock from '../wellness/BioClock.vue'
import EnergyPanel from '../wellness/EnergyPanel.vue'
import FactsPanel from '../wellness/FactsPanel.vue'
import InsightsPanel from '../wellness/InsightsPanel.vue'
import LandscapeHero from '../wellness/LandscapeHero.vue'
import MetricExplorer from '../wellness/MetricExplorer.vue'
import NightsPanel from '../wellness/NightsPanel.vue'
import SentinelPanel from '../wellness/SentinelPanel.vue'
import WeatherHero from '../wellness/WeatherHero.vue'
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
      <WeatherHero v-if="data.weather.today" :weather="data.weather" :today="data.today" />
      <header class="section"><h2>Tes constantes</h2><p>Chaque mesure depuis le premier jour, et ce qu'elle raconte aujourd'hui.</p></header>
      <MetricExplorer :health="data" />
      <FactsPanel class="span-12" :facts="data.facts" />
      <SentinelPanel :sentinel="data.sentinel" />
      <header class="section"><h2>Ton énergie</h2><p>Ce qui recharge ta batterie, ce qui la vide, et tes minutes d'activité.</p></header>
      <EnergyPanel class="span-7" :energy="data.energy" />
      <ActivityRing class="span-5" :activity="data.activity" />
      <header class="section"><h2>Ton sommeil</h2><p>Le moment où tu progresses vraiment.</p></header>
      <BioClock class="span-12" :clock="data.clock" />
      <NightsPanel v-if="data.nights.length" class="span-12" :nights="data.nights" />
      <InsightsPanel :insights="data.insights" />
      <template v-if="land && land.dates.length >= MIN_DAYS">
        <header class="section"><h2>Tes journées en relief</h2><p>Chaque ligne est une journée sur 24 h : les vallées sont tes nuits, les sommets tes efforts.</p></header>
        <LandscapeHero :key="`${land.dates.length} ${data.today}`" :health="data" :land="land" :metric="land.key" @metric="(m) => (metric = m)" />
      </template>
    </div>
  </div>
</template>
