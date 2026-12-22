<script setup>
// Tout ce qui a été accompli depuis le premier jour.
import { usePage } from '../lib/api'
import BeltPanel from '../odyssey/BeltPanel.vue'
import GlobePanel from '../odyssey/GlobePanel.vue'
import HelixHero from '../odyssey/HelixHero.vue'
import MilestonesPanel from '../odyssey/MilestonesPanel.vue'
import RecordsPanel from '../odyssey/RecordsPanel.vue'
import SkylinePanel from '../odyssey/SkylinePanel.vue'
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
      <TotalsBand :totals="data.totals" :streak="data.records.streak" />
      <BeltPanel class="span-4" :belt="data.belt" :runs="data.runs" :today="data.today" />
      <GlobePanel v-if="data.reach" class="span-8" :reach="data.reach" />
      <SkylinePanel class="span-7" :runs="data.runs" />
      <YearsPanel class="span-5" :years="data.years" :today="data.today" />
      <MilestonesPanel class="span-12" :milestones="data.milestones" />
      <RecordsPanel class="span-12" :records="data.records" :since="data.totals.since" :today="data.today" />
    </div>
  </div>
</template>
