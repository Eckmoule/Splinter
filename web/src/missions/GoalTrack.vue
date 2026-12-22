<script setup>
// Prochaines missions : frise jusqu'à l'objectif principal, avec le temps à battre de chaque course.
import { computed, ref } from 'vue'
import { clock, day, dayShort, daysBetween, num } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import GoalDialog from './GoalDialog.vue'

const props = defineProps({ missions: Array, today: String })
const editing = ref(undefined) // undefined : fermé ; null : nouvel objectif
/** Position sur la frise (%) : proportionnelle au temps, avec un écart minimal pour que les étiquettes respirent. */
const spots = computed(() => {
  const days = props.missions.map((m) => daysBetween(props.today, m.date))
  const span = Math.max(1, days.at(-1) ?? 1)
  const gap = Math.min(13, 78 / Math.max(1, days.length - 1))
  const out = days.map((d) => 5 + (d / span) * 88)
  for (let i = out.length - 2; i >= 0; i--) out[i] = Math.min(out[i], out[i + 1] - gap)
  for (let i = 0; i < out.length; i++) out[i] = Math.max(out[i], 12 + i * gap * 0.9)
  return out
})
const size = (m) => [`${num(m.distance_km, 1)} km`, m.d_plus_m && `${num(m.d_plus_m)} m D+`].filter(Boolean).join(' · ')

</script>

<template>
  <HudPanel title="Prochaines missions" :subtitle="missions.length ? undefined : 'Aucune course prévue pour l\'instant'" live>
    <template #actions><button type="button" class="btn" @click="editing = null"><Icon name="plus" :size="17" />Ajouter</button></template>

    <div v-if="missions.length" class="rail">
      <i class="line" /><i class="now" /><span class="today small">Aujourd'hui</span>
      <button v-for="(m, i) in missions" :key="m.id" type="button" class="node" :class="{ boss: m.main, low: i % 2 }" :style="{ left: `${spots[i]}%` }" :title="`Modifier « ${m.name} »`" @click="editing = m">
        <span class="pin"><Icon :name="m.main ? 'star' : 'depart'" :size="m.main ? 22 : 16" /></span>
        <span class="card">
          <b>{{ m.name }}</b>
          <em class="num">J-<CountUp :value="m.days_left" :ms="1200" /></em>
          <span class="small faint">{{ dayShort(m.date) }} · {{ size(m) }}</span>
          <span v-if="m.ref" class="small beat" :title="`${m.ref.name}, le ${day(m.ref.date)} : ${num(m.ref.km, 1)} km, ${num(m.ref.d_plus)} m D+`">à battre : {{ clock(m.ref.elapsed_s) }}</span>
        </span>
      </button>
    </div>
    <ul v-if="missions.length" class="list">
      <li v-for="m in missions" :key="m.id">
        <button type="button" :class="{ boss: m.main }" @click="editing = m"><b>{{ m.name }}</b><em class="num">J-{{ m.days_left }}</em><span class="small faint">{{ dayShort(m.date) }} · {{ size(m) }}<template v-if="m.ref"><br>à battre : {{ clock(m.ref.elapsed_s) }}</template></span></button>
      </li>
    </ul>

    <GoalDialog v-if="editing !== undefined" :goal="editing" @close="editing = undefined" />
  </HudPanel>
</template>

<style scoped>
.rail { position: relative; height: 250px; margin: 0 0 4px; }
.line { position: absolute; left: 0; right: 0; top: 50%; height: 2px; background: linear-gradient(90deg, var(--mint), var(--cyan) 40%, var(--gold)); box-shadow: 0 0 16px var(--cyan); }
.now { position: absolute; left: 0; top: 50%; width: 14px; height: 14px; margin: -6px 0 0 -2px; border-radius: 50%; background: var(--mint); box-shadow: 0 0 0 5px color-mix(in srgb, var(--mint) 25%, transparent), 0 0 24px var(--mint); animation: pulse 2s infinite; }
.today { position: absolute; left: 0; top: calc(50% + 16px); color: var(--mint); }
.node { position: absolute; top: 50%; width: 0; height: 0; border: 0; background: none; padding: 0; }
.pin { position: absolute; left: -17px; top: -17px; width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; background: #0a1a2b; border: 2px solid var(--cyan); color: var(--cyan); box-shadow: 0 0 22px -4px var(--cyan); transition: transform 0.25s; }
.node:hover .pin { transform: scale(1.15); }
.boss .pin { left: -24px; top: -24px; width: 48px; height: 48px; border-color: var(--gold); color: var(--gold); box-shadow: 0 0 34px -2px var(--gold); }
.card { position: absolute; left: 0; bottom: 26px; transform: translateX(-50%); display: flex; flex-direction: column; align-items: center; white-space: nowrap; line-height: 1.25; }
.low .card { bottom: auto; top: 26px; }
.boss .card { bottom: 32px; } .boss.low .card { bottom: auto; top: 32px; }
.card b { font-weight: 500; font-size: 15px; }
em { font-style: normal; font-size: 30px; font-weight: 600; line-height: 1.15; color: var(--cyan); text-shadow: 0 0 22px color-mix(in srgb, var(--cyan) 60%, transparent); }
.boss em { color: var(--gold); text-shadow: 0 0 26px color-mix(in srgb, var(--gold) 60%, transparent); }
.node.boss em { font-size: 42px; }
.beat { color: var(--ink-2); }
.list { display: none; list-style: none; margin: 0; padding: 0; }
.list button { width: 100%; display: grid; grid-template-columns: minmax(0, 1fr) auto; text-align: left; border: 0; background: none; padding: 10px 0; border-bottom: 1px solid var(--line); }
.list em { font-size: 24px; grid-row: span 2; align-self: center; }
@media (max-width: 1100px) {
  .rail { display: none; }
  .list { display: block; }
}
</style>
