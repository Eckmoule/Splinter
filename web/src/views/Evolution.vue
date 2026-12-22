<script setup>
// La progression dans le temps : niveau global, avant/maintenant, rendement, charge, volume, enseignements.
import { computed } from 'vue'
import AgePanel from '../evolution/AgePanel.vue'
import BeforeAfter from '../evolution/BeforeAfter.vue'
import FitnessPanel from '../evolution/FitnessPanel.vue'
import InsightsPanel from '../evolution/InsightsPanel.vue'
import MonthsPanel from '../evolution/MonthsPanel.vue'
import ScorePanel from '../evolution/ScorePanel.vue'
import TimeMachine from '../evolution/TimeMachine.vue'
import TrendPanel from '../evolution/TrendPanel.vue'
import { usePage } from '../lib/api'
import { C } from '../lib/charts'
import { fixed, num } from '../lib/format'
import PageState from '../ui/PageState.vue'

const { data, error } = usePage('evolution')
const pace = computed(() => data.value.fixed_pace)
const sum = computed(() => Object.fromEntries(data.value.then_now.map((m) => [m.key, m])))
const pacePoints = computed(() => pace.value.points.map((p) => [p.date, p.adjusted, p.id, `${num(p.hr)} bpm mesurés${p.temp != null ? ` par ${num(p.temp)} °C` : ''}`]))
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page">
      <TimeMachine :radar="data.radar" :races="data.races" />
      <header class="section"><h2>Avant, maintenant</h2><p>Tes premières semaines, la même période l'an dernier, et aujourd'hui.</p></header>
      <BeforeAfter :items="data.then_now" />
      <header class="section"><h2>Ton moteur</h2><p>Ce que ton cœur dépense pour avancer, sur le plat et hors fatigue.</p></header>
      <TrendPanel class="span-6" :title="`Fréquence cardiaque à ${pace.pace} /km`" :points="pacePoints" :trend="pace.trend" :summary="sum.fixed" :color="C.rose" :to="C.mint" unit="bpm" better="down" name="FC corrigée">
        Plus la courbe descend, moins ton cœur travaille à la même allure. Valeurs ramenées à {{ pace.reference_temp }} °C : la chaleur te coûte {{ fixed(pace.per_degree, 2) }} bpm par degré.
      </TrendPanel>
      <TrendPanel class="span-6" title="Distance parcourue par battement" :points="data.engine.points" :trend="data.engine.trend" :summary="sum.engine" :color="C.blue" :to="C.mint" unit="m" :digits="2" name="Par battement" :delay="80">
        Plus la courbe monte, plus chaque battement te porte loin. Mesuré sur les portions plates, entre la 5e et la 60e minute.
      </TrendPanel>
      <FitnessPanel class="span-8" :fitness="data.fitness" :races="data.races" />
      <TrendPanel class="span-4" title="VO2max" :points="data.vo2" :summary="sum.vo2" :color="C.violet" :to="C.cyan" :digits="1" name="VO2max" :height="260" :delay="80">Estimation de ta montre : le plafond de ton moteur aérobie.</TrendPanel>
      <MonthsPanel class="span-8" :months="data.months" :easy-hr="data.easy_hr" />
      <AgePanel v-if="data.fitness_age.length > 1" class="span-4" :points="data.fitness_age" />
      <TrendPanel class="span-4" title="Cœur au repos" :points="data.rhr" :summary="sum.rhr" :color="C.rose" :to="C.violet" unit="bpm" :digits="1" better="down" name="FC au repos" :height="220" domain="coeur">Moyenne par semaine. Un cœur entraîné bat moins vite au repos.</TrendPanel>
      <TrendPanel class="span-4" title="Variabilité cardiaque" :points="data.hrv" :summary="sum.hrv" :color="C.violet" :to="C.cyan" unit="ms" name="HRV nocturne" :height="220" domain="recup" :delay="60">Moyenne par semaine. Elle monte quand ton corps récupère bien.</TrendPanel>
      <ScorePanel v-if="data.endurance.length > 2" class="span-4" :endurance="data.endurance" :levels="data.endurance_levels" :hill="data.hill" />
      <InsightsPanel v-if="data.insights.length" class="span-12" :insights="data.insights" />
    </div>
  </div>
</template>
