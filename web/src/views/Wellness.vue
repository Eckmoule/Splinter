<script setup>
// Le très court terme : aujourd'hui et cette semaine, ce qui se dégrade, le sommeil, le calendrier récent ;
// en bas, les constantes depuis le premier jour, seule partie long terme (le Cockpit s'en charge).
import { usePage } from '../lib/api'
import InfoTip from '../ui/InfoTip.vue'
import PageState from '../ui/PageState.vue'
import BioClock from '../wellness/BioClock.vue'
import CalendarPanel from '../wellness/CalendarPanel.vue'
import CounterCard from '../wellness/CounterCard.vue'
import MetricExplorer from '../wellness/MetricExplorer.vue'
import NightPanel from '../wellness/NightPanel.vue'
import NightsPanel from '../wellness/NightsPanel.vue'
import SentinelPanel from '../wellness/SentinelPanel.vue'

const { data, error } = usePage('sante')
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page">
      <header class="section first">
        <h2>Aujourd'hui et cette semaine</h2>
        <p>La valeur du jour, ta moyenne sur 7 jours et leur écart avec ta normale. <InfoTip label="Ta normale">Ta normale : la valeur du milieu (médiane) des 60 jours qui précèdent ta semaine en cours. La bande claire des mini-courbes montre tes variations habituelles autour d'elle. La tendance compare tes 7 derniers jours aux 7 d'avant.</InfoTip></p>
      </header>
      <NightPanel v-if="data.night" class="night" :night="data.night" :today="data.today" />
      <div class="counters" :class="{ wide: !data.night }"><CounterCard v-for="(c, i) in data.counters" :key="c.key" :counter="c" :today="data.today" :delay="60 + i * 50" /></div>
      <SentinelPanel class="span-12" :sentinel="data.sentinel" :today="data.today" />
      <template v-if="data.clock">
        <header class="section"><h2>Ton sommeil</h2><p>Tes horaires, ta dette de la semaine et tes dernières nuits.</p></header>
        <BioClock class="span-12" :clock="data.clock" />
        <NightsPanel v-if="data.nights.length" class="span-12" :nights="data.nights" />
      </template>
      <header class="section"><h2>Calendrier récent</h2><p>Comment tu as récupéré, et les jours où tu as couru.</p></header>
      <CalendarPanel class="span-12" :calendar="data.calendar" :today="data.today" />
      <header class="section"><h2>Tes constantes</h2><p>La vue long terme : chaque mesure depuis le premier jour.</p></header>
      <MetricExplorer :health="data" />
    </div>
  </div>
</template>

<style scoped>
.first { margin-top: 0; }
.section .tip { vertical-align: middle; margin: -4px 0; }
.night { grid-column: span 4; }
.counters { grid-column: span 8; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.counters.wide { grid-column: 1 / -1; }
@media (max-width: 1280px) { .night, .counters { grid-column: 1 / -1; } }
@media (max-width: 860px) { .counters { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; } }
</style>
