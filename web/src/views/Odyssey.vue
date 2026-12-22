<script setup>
// Tout ce qui a été accompli depuis le premier jour.
import { usePage } from '../lib/api'
import GlobePanel from '../odyssey/GlobePanel.vue'
import HelixHero from '../odyssey/HelixHero.vue'
import MilestonesPanel from '../odyssey/MilestonesPanel.vue'
import PizzaPanel from '../odyssey/PizzaPanel.vue'
import RecordsPanel from '../odyssey/RecordsPanel.vue'
import TierPanel from '../odyssey/TierPanel.vue'
import TotalsBand from '../odyssey/TotalsBand.vue'
import YearsPanel from '../odyssey/YearsPanel.vue'
import PageState from '../ui/PageState.vue'

const { data, error } = usePage('odyssee')
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page">
      <HelixHero :data="data" />
      <TotalsBand :totals="data.totals" :kcal-per-pizza="data.pizzas.kcal_per_pizza" />
      <TierPanel class="span-5" :tiers="data.tiers" />
      <GlobePanel v-if="data.reach" class="span-7" :reach="data.reach" />
      <PizzaPanel class="span-7" :pizzas="data.pizzas" />
      <YearsPanel class="span-5" :years="data.years" :today="data.today" />
      <MilestonesPanel class="span-12" :milestones="data.milestones" />
      <RecordsPanel class="span-12" :records="data.records" :since="data.totals.since" :today="data.today" />
    </div>
  </div>
</template>
