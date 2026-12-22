<script setup>
// Météo intérieure : chaque jour a sa météo, calculée depuis le sommeil, l'énergie, le stress et la récupération.
import { computed, ref } from 'vue'
import { DAYS, MONTHS, addDays, day, duration, num, toDate } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'
import Segmented from '../ui/Segmented.vue'
import DayModal from './DayModal.vue'
import WeatherIcon from './WeatherIcon.vue'

const props = defineProps({ weather: Object, today: String })
const span = ref(window.innerWidth < 860 ? 13 : 26)
const choices = [{ id: 13, label: '3 mois' }, { id: 26, label: '6 mois' }, { id: 52, label: '1 an' }]
const opened = ref(null)
const now = computed(() => props.weather.today)

/** Semaines (colonnes, du lundi au dimanche) jusqu'à aujourd'hui. */
const weeks = computed(() => {
  const w = props.weather
  const end = toDate(props.today)
  const monday = addDays(props.today, -((end.getDay() + 6) % 7))
  const out = []
  for (let k = span.value - 1; k >= 0; k--) {
    const start = addDays(monday, -7 * k)
    const days = []
    for (let j = 0; j < 7; j++) {
      const iso = addDays(start, j)
      const i = Math.round((toDate(iso) - toDate(w.start)) / 86400000)
      const future = iso > props.today
      days.push({ iso, future, code: !future && i >= 0 ? w.codes[i] : null, score: i >= 0 ? w.scores[i] : null, signal: i >= 0 && w.signals[i] >= 2 })
    }
    const first = toDate(start)
    out.push({ start, days, month: first.getDate() <= 7 ? MONTHS[first.getMonth()] : '' })
  }
  return out
})
const counts = computed(() => {
  const c = { soleil: 0, eclaircies: 0, nuageux: 0, orage: 0, signal: 0 }
  weeks.value.forEach((w) => w.days.forEach((d) => { if (d.code) c[d.code] += 1; if (d.signal) c.signal += 1 }))
  return c
})
const LEGEND = ['soleil', 'eclaircies', 'nuageux', 'orage']
const tip = (d) => (d.code ? `${day(d.iso)} : ${props.weather.names[d.code]} (${num(d.score)}/100)${d.signal ? ' · la sentinelle a vu plusieurs capteurs s’écarter' : ''}` : `${day(d.iso)} : pas assez de mesures`)
const partText = computed(() => {
  const t = now.value
  if (!t) return []
  return [
    { key: 'sleep', label: 'Sommeil', value: t.sleep_score != null ? `${num(t.sleep_score)}/100` : '–', note: t.sleep_s ? duration(t.sleep_s) : '' },
    { key: 'battery', label: 'Énergie au réveil', value: t.bb_wake != null ? `${num(t.bb_wake)} %` : '–', note: 'Body Battery' },
    { key: 'calm', label: 'Stress', value: t.stress_avg != null ? num(t.stress_avg) : '–', note: t.stress_avg == null ? '' : t.stress_avg <= 25 ? 'journée calme' : t.stress_avg <= 40 ? 'modéré' : 'élevé' },
    { key: 'recovery', label: 'Récupération', value: t.hrv != null ? `HRV ${num(t.hrv)} ms` : '–', note: [t.hrv_normal != null ? `normale ${num(t.hrv_normal)}` : '', t.rhr != null ? `FC repos ${num(t.rhr)}${t.rhr_normal != null ? ` (${num(t.rhr_normal)})` : ''}` : ''].filter(Boolean).join(' · ') },
  ].map((p) => ({ ...p, score: t.parts[p.key] }))
})
const tone = (v) => (v == null ? '' : v >= 75 ? 'good' : v >= 55 ? 'ok' : v >= 40 ? 'meh' : 'bad')
</script>

<template>
  <HudPanel class="span-12 weather" title="Ta météo intérieure" subtitle="Chaque jour, une météo : ton sommeil, ton énergie au réveil, ton stress et ta récupération" :delay="40">
    <template #actions>
      <InfoTip label="Comment est calculée la météo">
        Une note de 0 à 100 par jour : le score de sommeil (30 %), l'énergie au réveil (25 %), le calme de la journée (20 %) et la récupération (25 %), c'est-à-dire ta HRV et ta FC repos comparées à leur normale des 60 jours précédents.
        <br><br><template v-for="l in weather.levels" :key="l.code"><b>{{ l.name }}</b> : {{ l.from ? `${l.from} et plus` : `moins de ${weather.levels.at(-2).from}` }}. </template>
        <br><br>Le thermomètre marque les nuits où la sentinelle a vu au moins deux capteurs s'écarter de leur normale (température, respiration, oxygène, FC repos, HRV).
      </InfoTip>
    </template>
    <div class="grid">
      <div v-if="now" class="now">
        <WeatherIcon :code="now.code" :signal="now.signal >= 2" :size="132" />
        <div class="head">
          <span class="eyebrow">{{ now.date === today ? "Aujourd'hui" : day(now.date) }}</span>
          <h3>{{ now.name }}</h3>
          <span class="score num">{{ num(now.score) }}<small>/100</small></span>
        </div>
        <ul class="parts">
          <li v-for="p in partText" :key="p.key" :class="tone(p.score)" :title="p.score != null ? `Note : ${num(p.score)}/100` : 'Pas de mesure'">
            <span class="small muted">{{ p.label }}</span><b class="num">{{ p.value }}</b><small class="faint">{{ p.note }}</small>
          </li>
        </ul>
        <button type="button" class="btn small" @click="opened = now.date">Voir la journée heure par heure</button>
      </div>
      <div class="cal">
        <div class="top">
          <ul class="legend small">
            <li v-for="c in LEGEND" :key="c"><WeatherIcon :code="c" :size="22" still />{{ weather.names[c] }} <b class="num">{{ counts[c] }}</b></li>
            <li><WeatherIcon signal :size="22" still />Signal <b class="num">{{ counts.signal }}</b></li>
          </ul>
          <Segmented v-model="span" :options="choices" label="Période du calendrier" />
        </div>
        <div class="board" :style="{ '--cols': weeks.length }">
          <span class="corner" />
          <span v-for="(w, k) in weeks" :key="`m${w.start}`" class="month small faint" :style="{ gridColumn: k + 2 }">{{ w.month }}</span>
          <template v-for="r in 7" :key="r">
            <span class="wd small faint" :style="{ gridRow: r + 1 }">{{ r % 2 ? DAYS[r % 7].slice(0, 3) : '' }}</span>
          </template>
          <template v-for="(w, k) in weeks" :key="w.start">
            <button v-for="(d, j) in w.days" :key="d.iso" type="button" class="cell" :class="{ future: d.future, empty: !d.code && !d.future, today: d.iso === today }"
              :style="{ gridColumn: k + 2, gridRow: j + 2, animationDelay: `${k * 28 + j * 6}ms` }" :disabled="d.future" :title="tip(d)" :aria-label="tip(d)" @click="opened = d.iso">
              <WeatherIcon v-if="d.code" :code="d.code" :signal="d.signal" :size="64" />
            </button>
          </template>
        </div>
        <p class="small faint">Clique sur un jour pour le revoir heure par heure.</p>
      </div>
    </div>
    <DayModal v-if="opened" :date="opened" :names="weather.names" :max="today" @close="opened = null" @go="(iso) => (opened = iso)" />
  </HudPanel>
</template>

<style scoped>
.grid { display: grid; grid-template-columns: minmax(300px, 0.8fr) minmax(0, 2.2fr); gap: 28px; align-items: start; }
.now { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
.head { display: flex; flex-direction: column; }
.head h3 { margin: 2px 0 0; font-size: 34px; font-weight: 600; }
.score { font-size: 22px; color: var(--ink-2); } .score small { font-size: 14px; color: var(--ink-3); margin-left: 2px; }
.parts { list-style: none; margin: 0; padding: 0; width: 100%; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.parts li { --c: var(--line-2); display: flex; flex-direction: column; padding: 8px 12px; border-radius: 12px; border: 1px solid var(--line); border-left: 3px solid var(--c); background: rgba(6, 13, 23, 0.6); line-height: 1.25; min-width: 0; }
.parts b { font-weight: 500; font-size: 17px; white-space: nowrap; }
.parts small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.good { --c: var(--mint); } .ok { --c: var(--cyan); } .meh { --c: var(--orange); } .bad { --c: var(--bad); }
.cal { min-width: 0; display: flex; flex-direction: column; gap: 10px; }
.top { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.legend { list-style: none; margin: 0; padding: 0; display: flex; gap: 6px 16px; flex-wrap: wrap; color: var(--ink-2); }
.legend li { display: flex; align-items: center; gap: 6px; } .legend b { font-weight: 500; color: var(--ink); }
.board { display: grid; grid-template-columns: 30px repeat(var(--cols), minmax(0, 1fr)); grid-template-rows: 18px repeat(7, auto); gap: 3px; }
.month { grid-row: 1; white-space: nowrap; overflow: visible; }
.wd { grid-column: 1; align-self: center; }
.cell { aspect-ratio: 1; padding: 8%; border-radius: 22%; border: 1px solid transparent; background: rgba(126, 203, 255, 0.04); display: grid; place-items: center; cursor: pointer; opacity: 0; animation: pop 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) forwards; transition: background 0.2s, border-color 0.2s, transform 0.2s; }
.cell :deep(svg) { width: 100%; height: 100%; }
.cell:hover { background: rgba(126, 203, 255, 0.12); border-color: var(--line-2); transform: scale(1.12); z-index: 1; }
.cell.today { border-color: var(--accent); box-shadow: 0 0 14px -4px var(--accent); }
.cell.empty { background: rgba(126, 203, 255, 0.025); }
.cell.future { visibility: hidden; }
:global(.still) .cell { animation: none; opacity: 1; }
@keyframes pop { from { opacity: 0; transform: scale(0.6); } to { opacity: 1; transform: none; } }
@media (max-width: 1280px) { .grid { grid-template-columns: minmax(0, 1fr); } .now { display: grid; grid-template-columns: auto 1fr; align-items: center; } .parts, .now .btn { grid-column: 1 / -1; } }
@media (max-width: 860px) { .board { grid-template-columns: 22px repeat(var(--cols), minmax(0, 1fr)); gap: 2px; } .month { font-size: 10px; } .wd { font-size: 10px; } .head h3 { font-size: 26px; } }
</style>
