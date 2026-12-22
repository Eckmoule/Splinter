<script setup>
// Sentinelle : cinq capteurs de nuit comparés à leur normale ; elle s'allume quand plusieurs s'écartent ensemble.
import { computed } from 'vue'
import { day, dayShort, fixed, num, signed } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ sentinel: Object })
const SHORT = { skin_temp_dev_c: 'température', respiration: 'respiration', spo2: 'oxygène', rhr: 'FC repos', hrv_night: 'HRV' }
const show = (s, v) => (v == null ? '–' : s.digits ? fixed(v, s.digits) : num(v))
const state = computed(() => {
  const n = props.sentinel.today.count
  if (n >= 3) return { tone: 'alert', title: `${n} capteurs s'écartent ensemble`, text: 'Ton corps envoie plusieurs signaux en même temps : souvent le début d’un rhume, une grosse fatigue, ou un effet de la chaleur ou de l’alcool. Lève le pied et surveille les prochaines nuits.' }
  if (n === 2) return { tone: 'watch', title: 'Deux capteurs s’écartent ensemble', text: 'À surveiller : si ça dure, ton corps lutte peut-être contre quelque chose. Une nuit isolée n’est souvent rien.' }
  return { tone: 'calm', title: 'Tout est calme', text: n === 1 ? 'Un seul capteur s’écarte de sa normale : rien d’inquiétant tant qu’il est seul.' : 'Tes cinq capteurs sont dans leur normale.' }
})
/** Petite courbe des 60 dernières nuits, avec la normale en pointillé. */
function spark(s) {
  const pts = s.spark
  const values = pts.flatMap((p) => [p[1], p[2]]).filter((v) => v != null)
  if (values.length < 2) return null
  const [lo, hi] = [Math.min(...values), Math.max(...values)]
  const y = (v) => 34 - ((v - lo) / (hi - lo || 1)) * 30
  const x = (i) => (i / (pts.length - 1)) * 200
  const path = (k) => {
    let d = ''
    let pen = false // un trou dans les mesures interrompt la ligne
    pts.forEach((p, i) => {
      if (p[k] == null) { pen = false; return }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p[k]).toFixed(1)}`
      pen = true
    })
    return d
  }
  return { value: path(1), normal: path(2) }
}
const sparks = computed(() => Object.fromEntries(props.sentinel.sensors.map((s) => [s.key, spark(s)])))
const episodes = computed(() => props.sentinel.episodes.slice(0, 6))
const tone = (s) => (s.flag ? 'flag' : (s.level ?? 0) >= 0.6 ? 'near' : '')
</script>

<template>
  <HudPanel class="span-12" title="Sentinelle" subtitle="Cinq capteurs de ta montre, la nuit, comparés à leur normale des 30 nuits précédentes" :delay="60">
    <template #actions>
      <InfoTip label="Comment marche la sentinelle">
        Un capteur « s'écarte » quand il dépasse nettement sa normale dans le mauvais sens : température cutanée +0,6 °C, respiration +1 par minute, oxygène −2 points, FC repos +4 bpm, HRV −15 % (ou plus de 2,5 fois sa variation habituelle).
        Un capteur seul, c'est souvent une nuit agitée. Quand plusieurs s'écartent ensemble, c'est un signal à écouter.
        <br><br><b>Un simple signal, pas un avis médical.</b>
      </InfoTip>
    </template>
    <div class="status" :class="state.tone">
      <span class="light" aria-hidden="true" />
      <div><b>{{ state.title }}</b><p class="small muted">{{ state.text }}</p></div>
    </div>
    <ul class="sensors">
      <li v-for="s in sentinel.sensors" :key="s.key" :class="tone(s)">
        <span class="label small muted">{{ s.label }}</span>
        <b class="num">{{ show(s, s.value) }}<small>{{ s.unit }}</small></b>
        <span class="small num" :class="s.flag ? 'down' : 'faint'">{{ s.normal != null ? `normale ${show(s, s.normal)} · ${s.dev ? signed(s.dev, s.digits) : '='}` : 'pas encore de normale' }}</span>
        <svg v-if="sparks[s.key]" viewBox="0 0 200 38" preserveAspectRatio="none" aria-hidden="true">
          <path :d="sparks[s.key].normal" class="normal" vector-effect="non-scaling-stroke" />
          <path :d="sparks[s.key].value" class="value" vector-effect="non-scaling-stroke" />
        </svg>
        <small class="faint">{{ s.worse === 'up' ? 'inquiète quand il monte' : 'inquiète quand il baisse' }}</small>
      </li>
    </ul>
    <div class="history">
      <h4 class="small muted">Les nuits où plusieurs capteurs se sont écartés ensemble, sur un an</h4>
      <ul v-if="episodes.length">
        <li v-for="e in episodes" :key="e.from" :class="{ strong: e.peak >= 3 }">
          <b class="num">{{ e.from === e.to ? day(e.from) : `${dayShort(e.from)} → ${day(e.to)}` }}</b>
          <span class="small muted">{{ e.sensors.map((k) => SHORT[k]).join(', ') }}</span>
        </li>
      </ul>
      <p v-else class="small faint">Aucune sur les douze derniers mois.</p>
      <p v-if="sentinel.episodes.length > episodes.length" class="small faint">Et {{ sentinel.episodes.length - episodes.length }} autre(s) plus ancienne(s).</p>
    </div>
  </HudPanel>
</template>

<style scoped>
.status { --c: var(--mint); display: flex; align-items: center; gap: 14px; padding: 12px 16px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--c) 40%, transparent); background: color-mix(in srgb, var(--c) 8%, rgba(6, 13, 23, 0.7)); }
.status.watch { --c: var(--orange); } .status.alert { --c: var(--bad); }
.status b { font-size: 17px; font-weight: 500; color: var(--c); }
.status p { margin: 2px 0 0; }
.light { flex: none; width: 16px; height: 16px; border-radius: 50%; background: var(--c); box-shadow: 0 0 0 4px color-mix(in srgb, var(--c) 22%, transparent), 0 0 22px var(--c); animation: beat 2.4s ease-in-out infinite; }
:global(.still) .light { animation: none; }
@keyframes beat { 50% { box-shadow: 0 0 0 7px color-mix(in srgb, var(--c) 10%, transparent), 0 0 30px var(--c); } }
.sensors { list-style: none; margin: 14px 0 0; padding: 0; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.sensors li { --c: var(--line); display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--c); background: rgba(6, 13, 23, 0.6); min-width: 0; }
.sensors li.near { --c: color-mix(in srgb, var(--orange) 50%, transparent); }
.sensors li.flag { --c: var(--bad); box-shadow: 0 0 22px -10px var(--bad); }
.sensors b { font-size: 24px; font-weight: 500; } .sensors b small { font-size: 13px; color: var(--ink-3); margin-left: 4px; font-weight: 400; }
.sensors svg { width: 100%; height: 38px; margin: 4px 0 2px; }
.sensors .normal { fill: none; stroke: rgba(255, 255, 255, 0.35); stroke-width: 1; stroke-dasharray: 3 3; }
.sensors .value { fill: none; stroke: var(--cyan); stroke-width: 1.6; filter: drop-shadow(0 0 4px var(--cyan)); }
.sensors li.flag .value { stroke: var(--bad); filter: drop-shadow(0 0 4px var(--bad)); }
.history { margin-top: 14px; }
.history h4 { margin: 0 0 8px; font-weight: 400; }
.history ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px 18px; }
.history li { display: flex; flex-direction: column; padding-left: 12px; border-left: 2px solid var(--orange); line-height: 1.3; }
.history li.strong { border-left-color: var(--bad); }
.history b { font-weight: 500; font-size: 14px; }
@media (max-width: 1280px) { .sensors { grid-template-columns: repeat(3, minmax(0, 1fr)); } .history ul { grid-template-columns: 1fr 1fr; } }
@media (max-width: 860px) { .sensors { grid-template-columns: 1fr 1fr; } .history ul { grid-template-columns: 1fr; } }
</style>
