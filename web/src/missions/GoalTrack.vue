<script setup>
// Prochaines missions : frise jusqu'à l'objectif principal, et comparaison avec la préparation de l'an dernier.
import { computed, ref } from 'vue'
import { C, base, bubble, glow, row, tooltip, yAxis } from '../lib/charts'
import { clock, day, dayShort, daysBetween, num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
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

const main = computed(() => props.missions.find((m) => m.main && m.ghost?.then_curve) ?? null)
const ahead = computed(() => main.value && main.value.ghost.now.ctl - main.value.ghost.then.ctl)
const NOW = 'Toi, maintenant'
const option = computed(() => {
  const g = main.value.ghost
  const before = `Préparation ${main.value.ref.date.slice(0, 4)}`
  return {
    ...base({ grid: { left: 0, right: 18, top: 16, bottom: 0, containLabel: true } }),
    tooltip: tooltip((items) => {
      const shown = items.filter((i) => !i.seriesName.startsWith('_'))
      return shown.length ? bubble(`${num(Math.abs(shown[0].value[0]))} jours avant la course`, shown.map((i) => row(i.seriesName === NOW ? C.cyan : C.violet, i.seriesName, num(i.value[1]))).join('')) : ''
    }),
    xAxis: {
      type: 'value', min: -200, max: 0, interval: 50, splitLine: { show: false }, axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } },
      axisLabel: { color: C.ink3, formatter: (v) => (v === 0 ? 'Course' : `J${v}`) },
    },
    yAxis: yAxis((v) => num(v), { splitNumber: 4 }),
    series: [
      ...glow(before, g.then_curve, C.violet, { area: 0.14, lineStyle: { width: 2, color: C.violet, type: [6, 5] } }),
      ...glow(NOW, g.now_curve, C.cyan, { width: 3.5, pulse: true, z: 6 }),
    ],
  }
})
const versus = computed(() => {
  const { now, then } = main.value.ghost
  return [['Fond', now.ctl, then.ctl, ''], ['Volume', now.km, then.km, 'km/sem.'], ['Dénivelé', now.d_plus, then.d_plus, 'm/sem.'], ['Plus longue sortie', now.longest, then.longest, 'km']]
})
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

    <div v-if="main" class="ghost">
      <div>
        <h4>Toi contre toi <InfoTip label="Principe">Ta charge de fond actuelle, comparée à celle que tu avais au même nombre de jours de {{ main.ref.name }}. Volume, dénivelé et plus longue sortie portent sur les six semaines précédentes.</InfoTip></h4>
        <p class="lead"><b :class="ahead >= 0 ? 'up' : 'watch'">{{ ahead >= 0 ? 'En avance' : 'En retard' }}</b> de {{ num(Math.abs(ahead), 1) }} point{{ Math.abs(ahead) >= 2 ? 's' : '' }} de fond sur ta préparation de {{ main.ref.date.slice(0, 4) }}, à {{ main.days_left }} jours du départ.</p>
        <table>
          <thead><tr><td /><th>Maintenant</th><th>{{ dayShort(main.ghost.then_date) }} {{ main.ghost.then_date.slice(0, 4) }}</th><th>Écart</th></tr></thead>
          <tbody>
            <tr v-for="[k, a, b, u] in versus" :key="k">
              <td class="muted">{{ k }}</td><td class="num"><b>{{ num(a, a < 100 ? 1 : 0) }}</b> <small>{{ u }}</small></td><td class="num faint">{{ num(b, b < 100 ? 1 : 0) }}</td>
              <td class="num" :class="a >= b ? 'up' : 'watch'">{{ signed(a - b, Math.abs(a - b) < 100 ? 1 : 0) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div>
        <p class="small faint">Charge de fond en approche de {{ main.name }} : <span style="color: var(--cyan)">toi, maintenant</span> et <span style="color: var(--violet)">ta préparation {{ main.ref.date.slice(0, 4) }}</span></p>
        <Chart :option="option" :height="250" label="Charge de fond avant la course, cette année et l'an dernier" />
      </div>
    </div>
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
.ghost { display: grid; grid-template-columns: minmax(320px, 1fr) minmax(0, 1.6fr); gap: 34px; border-top: 1px solid var(--line); padding-top: 18px; align-items: center; }
.ghost > div { min-width: 0; }
h4 { margin: 0; font-size: 20px; font-weight: 500; display: flex; align-items: center; gap: 6px; }
.lead { margin: 6px 0 12px; color: var(--ink-2); font-size: 16px; }
.lead b { font-weight: 600; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: right; font-weight: 400; color: var(--ink-3); font-size: 12.5px; padding: 4px 0 4px 10px; }
td { padding: 6px 0 6px 10px; border-top: 1px solid var(--line); text-align: right; }
thead td { border: 0; }
td:first-child { text-align: left; padding-left: 0; } td:not(:first-child) { white-space: nowrap; }
td small { color: var(--ink-3); }
td b { font-weight: 500; }
@media (max-width: 1100px) {
  .rail { display: none; }
  .list { display: block; }
  .ghost { grid-template-columns: minmax(0, 1fr); }
}
</style>
