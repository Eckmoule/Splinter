<script setup>
// Sentinelle : surveille sept constantes et ne montre que ce qui se dégrade ; sinon, un voyant vert par constante.
import { computed } from 'vue'
import { dayShort, duration, fixed, num, plural, signed, uncap } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import Spark from '../ui/Spark.vue'

const props = defineProps({ sentinel: Object, today: String })
const LEVEL = { 1: 'à surveiller', 2: 'sérieux' }
const NIGHTLY = ['respiration', 'skin_temp_dev_c', 'spo2'] // jugées sur la dernière nuit ; les autres sur 7 jours

const show = (x, v) => (v == null ? '–' : x.key === 'sleep_s' ? duration(Math.abs(v)) : `${x.key === 'skin_temp_dev_c' ? signed(v, 1) : x.digits ? fixed(v, x.digits) : num(v)}${x.unit ? ` ${x.unit}` : ''}`)
function period(a) {
  if (a.since === props.today) return a.key === 'night' || NIGHTLY.includes(a.key) ? 'la nuit dernière' : "depuis aujourd'hui"
  return `depuis le ${dayShort(a.since)}${a.days > 1 ? ` (${plural(a.days, 'jour')})` : ''}`
}
/** Ce qui a déclenché l'alerte, en chiffres, ligne par ligne. */
function facts(a) {
  if (a.key === 'night') return a.sensors.map((x) => `${x.label}\u00a0: ${show(x, x.value)}, normale ${show(x, x.normal)}`)
  if (a.key === 'sleep_s') return [`Il te manque ${duration(a.value)} sur les 7 dernières nuits, pour un besoin de ${duration(a.need)} par nuit.`]
  return [`${show(a, a.value)} ${NIGHTLY.includes(a.key) ? 'la dernière nuit' : 'en moyenne sur 7 jours'}, ta normale\u00a0: ${show(a, a.normal)}.`]
}
function light(x) {
  if (x.value == null) return { value: '–', note: 'pas de mesure' }
  if (x.key === 'sleep_s') return { value: show(x, x.value), note: x.value > 0 ? 'de dette sur 7 nuits' : "d'avance sur 7 nuits" }
  return { value: show(x, x.value), note: x.normal == null ? 'pas encore de normale' : `normale ${show(x, x.normal)}` }
}

const state = computed(() => {
  const { level, alerts, last } = props.sentinel
  if (level == null) return { tone: 'off', title: 'Pas de mesure récente', text: 'Aucune nuit reçue depuis deux jours. La sentinelle reprendra dès que ta montre aura synchronisé.' }
  if (level === 2) {
    return { tone: 'alert', title: alerts.length > 2 ? `${alerts.length} alertes en même temps` : 'Alerte sérieuse',
      text: 'Allège ou repousse tes séances dures le temps que ça redescende. Si ça dure, ou si tu te sens mal, parles-en à un médecin.' }
  }
  if (level === 1) return { tone: 'mild', title: alerts.length > 1 ? `${alerts.length} signes à surveiller` : 'Un signe à surveiller', text: 'Pas de quoi t’arrêter, mais garde un œil dessus les prochains jours.' }
  const names = last?.titles.slice(0, 2).map(uncap).join(' et ')
  const same = last?.from.slice(0, 7) === last?.to.slice(0, 7) // le mois n’est alors écrit qu’une fois
  return { tone: 'calm', title: 'Tout est stable', text: last ? `Dernière alerte ${last.from === last.to ? `le ${dayShort(last.to)}` : `du ${same ? Number(last.from.slice(8)) : dayShort(last.from)} au ${dayShort(last.to)}`} : ${names}.` : 'Aucune alerte depuis un an.' }
})
const stable = computed(() => props.sentinel.lights.filter((x) => x.state === 'ok'))
</script>

<template>
  <HudPanel title="Sentinelle" subtitle="Elle surveille sept constantes et te prévient quand l'une se dégrade" :delay="60">
    <template #actions>
      <InfoTip label="Comment marche la sentinelle">
        HRV, FC repos et stress : la moyenne de tes 7 derniers jours est comparée à ta normale. Sommeil : ta dette sur 7 nuits, à surveiller dès 5 h, sérieuse dès 7 h. Respiration, température de peau et oxygène : chaque nuit est comparée à ta normale.<br><br>
        Une nuit isolée ne compte pas : il faut que ça dure, ou que plusieurs capteurs s'écartent la même nuit. <b>Sérieux</b> : un gros écart, trois capteurs la même nuit, ou trois alertes en même temps.<br><br>
        <b>Un simple signal, pas un avis médical.</b>
      </InfoTip>
    </template>
    <div class="status" :class="state.tone">
      <span class="light" aria-hidden="true" />
      <div><b>{{ state.title }}</b><p class="small muted">{{ state.text }}</p></div>
    </div>
    <ul v-if="sentinel.alerts.length" class="alerts">
      <li v-for="a in sentinel.alerts" :key="a.key" :class="{ serious: a.level === 2 }">
        <div class="head"><h4>{{ a.title }}</h4><span class="tag small">{{ LEVEL[a.level] }}</span></div>
        <p class="small muted">{{ period(a) }}</p>
        <Spark v-if="a.spark" :points="a.spark" :low="a.low" :high="a.high" :height="48" color="var(--c)" />
        <p class="num facts"><span v-for="f in facts(a)" :key="f">{{ f }}</span></p>
        <p class="small muted">{{ a.text }}</p>
      </li>
    </ul>
    <p v-if="sentinel.alerts.length && stable.length" class="rest small muted">
      <span>Le reste est stable :</span><span v-for="x in stable" :key="x.key"><i aria-hidden="true" />{{ x.label }}</span>
    </p>
    <ul v-if="!sentinel.alerts.length" class="lights">
      <li v-for="x in sentinel.lights" :key="x.key" :class="x.state">
        <i aria-hidden="true" /><span class="small muted">{{ x.label }}</span><b class="num">{{ light(x).value }}</b><small class="faint num">{{ light(x).note }}</small>
      </li>
    </ul>
  </HudPanel>
</template>

<style scoped>
.status { --c: var(--ok); display: flex; align-items: center; gap: 16px; padding: 12px 18px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--c) 40%, transparent); background: color-mix(in srgb, var(--c) 8%, rgba(6, 13, 23, 0.7)); }
.status.off { --c: var(--ink-3); } .status.mild { --c: var(--orange); } .status.alert { --c: var(--bad); }
.status b { font-size: 19px; font-weight: 500; }
.status p { margin-top: 2px; }
.light { flex: none; width: 16px; height: 16px; border-radius: 50%; background: var(--c); box-shadow: 0 0 0 4px color-mix(in srgb, var(--c) 22%, transparent), 0 0 22px var(--c); }
.status:is(.mild, .alert) .light { animation: pulse 1.8s ease-in-out infinite; }
ul { list-style: none; margin: 0; padding: 0; display: grid; }
.alerts { grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 12px; }
.alerts li { --c: var(--orange); display: flex; flex-direction: column; gap: 6px; padding: 14px 16px; border-radius: 14px; border: 1px solid var(--line); border-left: 3px solid var(--c); background: rgba(6, 13, 23, 0.6); min-width: 0; }
.alerts li.serious { --c: var(--bad); }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
h4 { margin: 0; font-size: 17px; font-weight: 500; }
.facts span { display: block; }
.tag { flex: none; padding: 2px 10px; border-radius: 999px; border: 1px solid var(--c); background: color-mix(in srgb, var(--c) 18%, transparent); }
.rest { display: flex; flex-wrap: wrap; gap: 4px 16px; }
i { flex: none; width: 9px; height: 9px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 10px var(--ok); }
.rest i { display: inline-block; margin-right: 7px; }
.lights { grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 10px; }
.lights li { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 1px 9px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.6); }
.lights b { grid-column: 2; font-size: 19px; font-weight: 500; line-height: 1.2; }
.lights small { grid-column: 2; font-size: 12px; line-height: 1.3; }
.lights .unknown i { background: var(--ink-3); box-shadow: none; }
@media (max-width: 1500px) { .lights { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
@media (max-width: 860px) { .lights { grid-template-columns: repeat(2, minmax(0, 1fr)); } .status { padding: 12px 14px; } }
@media (max-width: 560px) {
  .lights { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .lights li { grid-template-columns: auto minmax(0, 1fr) auto; padding: 7px 2px; border: 0; border-top: 1px solid var(--line); border-radius: 0; background: none; }
  .lights li:first-child { border-top: 0; }
  .lights b { grid-area: 1 / 3 / 3 / 4; }
}
</style>
