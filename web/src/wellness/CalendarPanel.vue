<script setup>
// Les six dernières semaines, une case par jour colorée selon la récupération ; un clic ouvre la journée heure par heure.
import { computed, ref } from 'vue'
import { DAYS, MONTHS, addDays, cap, day, duration, num, plural, toDate } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import DayModal from './DayModal.vue'

const props = defineProps({ calendar: Object, today: String })
const COLOR = { top: 'var(--mint)', ok: 'var(--blue)', meh: 'var(--orange)', low: 'var(--bad)' }
const opened = ref(null)
const pointed = ref(null)

/** Du lundi de la première semaine au dimanche de la semaine en cours ; `d` est nul pour un jour à venir. */
const cells = computed(() => {
  const first = props.calendar.days[0].date
  const start = addDays(first, -((toDate(first).getDay() + 6) % 7))
  const known = new Map(props.calendar.days.map((d) => [d.date, d]))
  const out = []
  for (let iso = start; iso <= props.today || out.length % 7; iso = addDays(iso, 1)) {
    const n = toDate(iso).getDate()
    out.push({ iso, n, month: n === 1 || iso === start ? MONTHS[toDate(iso).getMonth()] : '', d: known.get(iso) })
  }
  return out
})
const legend = computed(() => props.calendar.levels.map((l) => ({ ...l, n: props.calendar.days.filter((d) => d.level === l.key).length })))
const latest = computed(() => props.calendar.days.findLast((d) => d.score != null) ?? props.calendar.days.at(-1))
const shown = computed(() => pointed.value ?? latest.value)
const title = (d) => `${cap(DAYS[toDate(d.date).getDay()])} ${day(d.date)}`
const run = (d) => `${num(d.run.km, 1)} km${d.run.d_plus >= 10 ? `, ${num(d.run.d_plus)} m D+` : ''}`
const tip = (d) => `${title(d)} : ${d.score == null ? 'pas assez de mesures' : `${d.name.toLowerCase()}, ${d.score} sur 100`}${d.run ? ` · ${plural(d.run.n, 'sortie')}, ${run(d)}` : ''}`
</script>

<template>
  <HudPanel title="Récupération, jour par jour" subtitle="Les six dernières semaines ; clique sur un jour pour le revoir heure par heure" :delay="60">
    <template #actions>
      <InfoTip label="Comment est notée la récupération">
        Une note de 0 à 100 par jour : la HRV de la nuit (40 %), le score de sommeil (35 %) et le calme de la journée (25 %). Pour la HRV et le stress, 60 correspond à ta normale des deux derniers mois.<br><br>
        <template v-for="(l, i) in calendar.levels" :key="l.key"><b>{{ l.name }}</b> : {{ l.from ? `${l.from} et plus` : `moins de ${calendar.levels[i - 1].from}` }}. </template>
        Aujourd'hui, le stress n'est pas encore compté.
      </InfoTip>
    </template>
    <div class="wrap">
      <div>
        <div class="board" @pointerleave="pointed = null">
          <span v-for="k in 7" :key="k" class="wd small faint">{{ DAYS[k % 7] }}</span>
          <template v-for="c in cells" :key="c.iso">
            <button v-if="c.d" type="button" class="cell" :class="{ today: c.iso === today, on: c.d === shown }" :style="{ '--c': COLOR[c.d.level] ?? 'var(--line-2)' }" :aria-label="tip(c.d)"
              @pointerenter="pointed = c.d" @focus="pointed = c.d" @click="opened = c.iso">
              <span class="num">{{ c.n }}<small v-if="c.month" class="month">{{ c.month }}</small></span>
              <em v-if="c.d.run" class="num"><i /><span>{{ num(c.d.run.km, 1) }} km</span></em>
              <u v-if="c.d.score != null"><s :style="{ width: `${c.d.score}%` }" /></u>
            </button>
            <span v-else class="cell off num">{{ c.n }}</span>
          </template>
        </div>
        <ul class="legend small muted">
          <li v-for="l in legend" :key="l.key"><i :style="{ background: COLOR[l.key] }" />{{ l.name }} <b class="num">{{ plural(l.n, 'jour') }}</b></li>
          <li><i class="run" />Jour de sortie</li>
        </ul>
      </div>
      <div class="read" :style="{ '--c': COLOR[shown.level] ?? 'var(--ink-3)' }">
        <p class="eyebrow">{{ title(shown) }}</p>
        <p class="state"><strong>{{ shown.name ?? 'Pas assez de mesures' }}</strong><span v-if="shown.score != null" class="num muted">{{ shown.score }}<small>/100</small></span></p>
        <dl>
          <div><dt>HRV de la nuit</dt><dd class="num">{{ shown.hrv != null ? `${num(shown.hrv)} ms` : '–' }}<small v-if="shown.hrv_normal != null">normale {{ num(shown.hrv_normal) }}</small></dd></div>
          <div><dt>Sommeil</dt><dd class="num">{{ duration(shown.sleep_s) }}<small v-if="shown.sleep_score != null">score {{ num(shown.sleep_score) }}</small></dd></div>
          <div><dt>Stress du jour</dt><dd class="num">{{ shown.stress != null ? num(shown.stress) : shown.date === today ? 'en cours' : '–' }}<small v-if="shown.stress_normal != null">normale {{ num(shown.stress_normal) }}</small></dd></div>
          <div><dt>Sortie</dt><dd class="num">{{ shown.run ? run(shown) : 'aucune' }}</dd></div>
        </dl>
        <button type="button" class="btn small" @click="opened = shown.date">Voir heure par heure</button>
      </div>
    </div>
    <DayModal v-if="opened" :date="opened" :max="today" @close="opened = null" @go="(iso) => (opened = iso)" />
  </HudPanel>
</template>

<style scoped>
.wrap { display: grid; grid-template-columns: minmax(0, 2.1fr) minmax(280px, 1fr); gap: 32px; align-items: start; }
.board { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 6px; }
.wd { text-align: center; padding-bottom: 2px; }
.cell { position: relative; display: flex; justify-content: space-between; align-items: flex-start; gap: 6px; min-height: 58px; padding: 8px 10px 14px; border-radius: 12px; border: 1px solid transparent; font-size: 15px; text-align: left; background: color-mix(in srgb, var(--c) 24%, rgba(6, 13, 23, 0.8)); transition: background 0.2s, border-color 0.2s; }
button.cell:hover, .cell.on { border-color: var(--c); background: color-mix(in srgb, var(--c) 38%, rgba(6, 13, 23, 0.8)); }
.cell.today { box-shadow: 0 0 0 2px var(--bg-2), 0 0 0 4px var(--ink); font-weight: 600; }
.cell.off { background: rgba(126, 203, 255, 0.03); color: var(--ink-3); opacity: 0.55; }
.cell > span { white-space: nowrap; }
.month { margin-left: 5px; font-size: inherit; color: inherit; }
em { display: inline-flex; align-items: center; gap: 6px; font-style: normal; font-size: 12.5px; font-weight: 400; color: var(--ink); white-space: nowrap; }
i { display: inline-block; flex: none; width: 9px; height: 9px; border-radius: 3px; }
em i, i.run { border-radius: 50%; background: var(--gold); box-shadow: 0 0 8px var(--gold); }
u { position: absolute; left: 10px; right: 10px; bottom: 7px; height: 3px; border-radius: 3px; background: rgba(255, 255, 255, 0.12); overflow: hidden; }
s { display: block; height: 100%; border-radius: 3px; background: var(--c); }
.legend { list-style: none; margin: 14px 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px 20px; }
.legend li { display: flex; align-items: center; gap: 7px; } .legend b { font-weight: 500; color: var(--ink); }
.read { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; padding: 16px 18px 18px; border-radius: 16px; border: 1px solid var(--line); border-top: 3px solid var(--c); background: rgba(6, 13, 23, 0.6); }
.state { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; font-size: 20px; } .state strong { font-size: 28px; font-weight: 500; line-height: 1.15; }
dl { margin: 0; width: 100%; display: flex; flex-direction: column; }
dl > div { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-top: 1px solid var(--line); font-size: 15px; }
dt { color: var(--ink-2); } dd { margin: 0; text-align: right; font-weight: 500; }
small { font-size: 12.5px; color: var(--ink-3); margin-left: 8px; font-weight: 400; } .state small { margin-left: 2px; }
@media (max-width: 1280px) { .wrap { grid-template-columns: minmax(0, 1fr); gap: 18px; } }
@media (max-width: 560px) {
  .board { gap: 4px; } .cell { min-height: 46px; padding: 5px 6px 11px; border-radius: 10px; font-size: 13.5px; }
  .month { display: block; margin: -2px 0 0; font-size: 11px; line-height: 1; }
  .cell em { position: absolute; right: 6px; top: 7px; } .cell em span { display: none; } .cell em i { width: 8px; height: 8px; }
  u { left: 6px; right: 6px; bottom: 5px; }
}
</style>
