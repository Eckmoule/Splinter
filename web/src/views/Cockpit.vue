<script setup>
// À l'instant T : forme du jour, radar, phase, courbe du niveau, toi contre toi, missions.
import LevelPanel from '../cockpit/LevelPanel.vue'
import MirrorPanel from '../cockpit/MirrorPanel.vue'
import NightPanel from '../cockpit/NightPanel.vue'
import PhasePanel from '../cockpit/PhasePanel.vue'
import RadarHero from '../cockpit/RadarHero.vue'
import TodayPanel from '../cockpit/TodayPanel.vue'
import VitalTile from '../cockpit/VitalTile.vue'
import WeekPanel from '../cockpit/WeekPanel.vue'
import { usePage } from '../lib/api'
import GoalTrack from '../missions/GoalTrack.vue'
import PageState from '../ui/PageState.vue'

const { data, error } = usePage('cockpit')
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page cockpit">
      <div class="stack left">
        <TodayPanel :index="data.index" />
        <NightPanel v-if="data.night" :night="data.night" />
      </div>
      <div class="center">
        <RadarHero :radar="data.radar" :tiers="data.tiers" />
        <blockquote>
          <svg viewBox="0 0 64 40" aria-hidden="true"><path d="M3 12C13 5 41 5 51 12l10-7-5 10 6 9-12-3C40 29 14 29 3 22Z" fill="var(--violet)" /><path d="M10 16.500c4-3 10-2.500 13 1.500-4 2.500-9.500 2.300-13-1.500ZM44 16.500c-4-3-10-2.500-13 1.500 4 2.500 9.500 2.300 13-1.500Z" fill="#eafcff" /></svg>
          <p><span class="eyebrow">Le mot du maître</span>{{ data.sensei }}</p>
        </blockquote>
      </div>
      <div class="stack right">
        <PhasePanel :phase="data.phase" :fitness="data.fitness" />
        <WeekPanel :week="data.week" :today="data.date" :last-run="data.last_run" />
      </div>
      <div class="vitals"><VitalTile v-for="(v, i) in data.vitals" :key="v.key" :vital="v" :delay="i * 60" /></div>
      <LevelPanel :class="data.mirror ? 'span-4' : 'span-12'" :levels="data.levels" :tiers="data.tiers" />
      <MirrorPanel v-if="data.mirror" class="span-8" :mirror="data.mirror" />
      <GoalTrack class="span-12" :missions="data.missions" :today="data.date" />
    </div>
  </div>
</template>

<style scoped>
.left, .right { grid-column: span 3; }
.left > :last-child, .right > :first-child { flex: 1; }
.center { grid-column: span 6; display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.center > :first-child { flex: 1; }
blockquote { margin: 0; display: flex; align-items: center; gap: 18px; padding: 14px 22px; border-radius: var(--radius); border: 1px solid color-mix(in srgb, var(--violet) 35%, transparent); background: linear-gradient(95deg, color-mix(in srgb, var(--violet) 18%, transparent), transparent 80%); }
blockquote svg { width: 54px; flex: none; filter: drop-shadow(0 0 12px var(--violet)); }
blockquote p { font-size: 17px; line-height: 1.45; }
blockquote .eyebrow { display: block; color: var(--violet); margin-bottom: 2px; }
.vitals { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 14px; }
@media (max-width: 1280px) {
  .left, .right { grid-column: span 6; order: 2; }
  .center { grid-column: 1 / -1; order: 1; }
  .page > :not(.center, .left, .right) { order: 3; }
  .vitals { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 860px) {
  .vitals { grid-template-columns: repeat(2, minmax(0, 1fr)); } .vitals > :last-child:nth-child(odd) { grid-column: 1 / -1; }
  blockquote p { font-size: 15.5px; }
}
</style>
