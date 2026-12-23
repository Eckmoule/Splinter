<script setup>
// À l'instant T : forme du jour, radar, phase, semaine, courbe du niveau, toi contre toi, missions.
import { computed } from 'vue'
import LevelPanel from '../cockpit/LevelPanel.vue'
import MirrorPanel from '../cockpit/MirrorPanel.vue'
import PhasePanel from '../cockpit/PhasePanel.vue'
import RadarHero from '../cockpit/RadarHero.vue'
import TodayPanel from '../cockpit/TodayPanel.vue'
import WeekPanel from '../cockpit/WeekPanel.vue'
import { usePage } from '../lib/api'
import { dayShort, uncap } from '../lib/format'
import GoalTrack from '../missions/GoalTrack.vue'
import Icon from '../ui/Icon.vue'
import PageState from '../ui/PageState.vue'

const { data, error } = usePage('cockpit')
const alert = computed(() => data.value?.alert && data.value.alert.titles.map(uncap).join(', '))
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page cockpit">
      <a v-if="alert" class="alert" href="#/sante"><i aria-hidden="true" /><span><b>Alerte de la sentinelle</b> depuis le {{ dayShort(data.alert.since) }} : {{ alert }}</span><span class="go">Voir dans Santé <Icon name="chevron" :size="16" /></span></a>
      <div class="stack left">
        <TodayPanel :index="data.index" />
        <LevelPanel :levels="data.levels" :weekly="data.levels_weekly" :tiers="data.tiers" />
      </div>
      <RadarHero class="center" :radar="data.radar" :tiers="data.tiers" />
      <PhasePanel class="right" :phase="data.phase" :fitness="data.fitness" />
      <WeekPanel :class="data.mirror ? 'span-4' : 'span-12'" :week="data.week" :today="data.date" :last-run="data.last_run" />
      <MirrorPanel v-if="data.mirror" class="span-8" :mirror="data.mirror" />
      <GoalTrack class="span-12" :missions="data.missions" :today="data.date" />
    </div>
  </div>
</template>

<style scoped>
.left, .right { grid-column: span 3; }
.left > :last-child { flex: 1; }
.center { grid-column: span 6; min-width: 0; }
.alert { grid-column: 1 / -1; display: flex; align-items: center; gap: 12px; padding: 11px 18px; border-radius: 14px; text-decoration: none; border: 1px solid color-mix(in srgb, var(--orange) 55%, transparent); background: color-mix(in srgb, var(--orange) 12%, rgba(6, 13, 23, 0.7)); }
.alert:hover { background: color-mix(in srgb, var(--orange) 20%, rgba(6, 13, 23, 0.7)); }
.alert i { flex: none; width: 11px; height: 11px; border-radius: 50%; background: var(--orange); box-shadow: 0 0 14px var(--orange); }
.alert b { font-weight: 600; }
.go { display: inline-flex; align-items: center; gap: 4px; margin-left: auto; white-space: nowrap; color: var(--orange); }
@media (max-width: 1280px) {
  .left, .right { grid-column: span 6; order: 2; overflow-anchor: none; } /* affichés après le radar : pas de repère de défilement ici */
  .center { grid-column: 1 / -1; order: 1; }
  .page > :not(.center, .left, .right, .alert) { order: 3; }
}
@media (max-width: 560px) { .alert { flex-wrap: wrap; } .alert > span:first-of-type { flex: 1 1 calc(100% - 40px); } .go { margin-left: 23px; } }
</style>
