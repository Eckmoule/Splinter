<script setup>
// La vue long terme : toutes tes constantes, du premier jour à aujourd'hui : choisis-en une, sa courbe et son calendrier s'affichent.
import { computed, ref } from 'vue'
import { C, alpha, base, bubble, glow, row, timeAxis, tooltip, yAxis } from '../lib/charts'
import { css, ramp } from '../lib/colors'
import { DAYS, MONTHS, addDays, cap, day, duration, fixed, month, num, signed, toDate } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
import Spark from '../ui/Spark.vue'

const props = defineProps({ health: Object })
// `better` : sens favorable ; absent quand il n'y en a pas. `partial` : compteur du jour, incomplet avant minuit
const METRICS = [
  { key: 'sleep', label: 'Sommeil', icon: 'lune', color: C.violet, better: 'up', from: (s) => s.sleep_s, show: duration, axis: (v) => `${num(v / 3600, 1)} h`, step: 3600, text: 'Durée de sommeil par nuit.' },
  { key: 'score', label: 'Score de sommeil', short: 'Score sommeil', icon: 'star', color: C.violet, better: 'up', unit: '/100', from: (s) => s.sleep_score, text: 'Note de Garmin : durée, phases, réveils et récupération.' },
  { key: 'hrv', label: 'HRV nocturne', icon: 'zap', color: '#7c8bff', better: 'up', unit: 'ms', from: (s) => s.hrv_night, text: 'Variabilité cardiaque pendant la nuit. Haute : ton système nerveux est disponible.' },
  { key: 'rhr', label: 'FC de repos', icon: 'coeur', color: C.rose, better: 'down', unit: 'bpm', from: (s) => s.rhr, text: 'Elle baisse avec la forme, et monte avec la fatigue, la chaleur ou un virus.' },
  { key: 'stress', label: 'Stress', icon: 'motion', color: C.orange, better: 'down', unit: '/100', partial: true, from: (s) => s.stress_avg, text: "Moyenne de la journée, déduite des variations de ton cœur. L'effort n'est pas compté." },
  { key: 'bb', label: 'Énergie au réveil', short: 'Énergie', icon: 'eclair', color: C.mint, better: 'up', unit: '%', from: (s) => s.bb_wake, text: 'Body Battery au lever : ce que la nuit a rechargé.' },
  { key: 'steps', label: 'Pas', icon: 'pas', color: C.cyan, better: 'up', partial: true, from: (s) => s.steps, text: 'Tous les pas de la journée, courses comprises.' },
  { key: 'kcal', label: 'Calories actives', short: 'Calories', icon: 'feu', color: C.gold, better: 'up', unit: 'kcal', partial: true, from: (s) => s.active_kcal, text: "Dépensées en bougeant, en plus du métabolisme de base." },
  { key: 'effort', label: 'Minutes intensives', short: 'Intensité', icon: 'temps', color: C.orange, better: 'up', unit: 'min', partial: true, from: (s) => s.moderate_min.map((v, i) => (v == null ? null : v + 2 * (s.vigorous_min[i] ?? 0))), text: "Par jour, l'effort soutenu comptant double. L'OMS conseille 150 par semaine, soit 21 par jour." },
  { key: 'breath', label: 'Respiration', icon: 'froid', color: '#5cc8ff', unit: '/min', digits: 1, from: (s) => s.respiration, text: 'Cycles par minute pendant la nuit. Très stable : une hausse nette peut annoncer un coup de fatigue.' },
  { key: 'skin', label: 'Température de peau', short: 'Température', icon: 'chaud', color: '#ff8f6b', unit: '°C', digits: 1, sign: true, from: (s) => s.skin_temp_dev_c, text: "Écart à ta normale pendant la nuit. Une hausse nette suit souvent une maladie ou une nuit chaude." },
  { key: 'spo2', label: 'Oxygène la nuit', short: 'Oxygène', icon: 'cible', color: '#6fe0d0', unit: '%', digits: 1, from: (s) => s.spo2, text: "Saturation moyenne en dormant. Elle baisse un peu en altitude." },
]
const SIGMA = 12 // jours
/** Tendance lissée, un point par semaine jusqu'à aujourd'hui ; null là où les mesures manquent. */
function trend(values) {
  const out = []
  for (let i = (values.length - 1) % 7; i < values.length; i += 7) {
    let [w, sum, n] = [0, 0, 0]
    for (let k = Math.max(0, i - 3 * SIGMA); k <= Math.min(values.length - 1, i + 3 * SIGMA); k++) {
      if (values[k] == null) continue
      const g = Math.exp(-0.5 * ((k - i) / SIGMA) ** 2)
      w += g
      sum += g * values[k]
      n++
    }
    out.push([i, n >= 8 ? sum / w : null])
  }
  return out
}
const items = computed(() => METRICS.map((m) => {
  const values = m.from(props.health.series).slice()
  if (m.partial) values[values.length - 1] = null
  const curve = trend(values)
  const known = curve.filter((p) => p[1] != null)
  const show = m.show ?? ((v) => (m.sign ? (Math.abs(v) < 0.05 ? '0' : signed(v, m.digits)) : m.digits ? fixed(v, m.digits) : num(v)))
  const [a, b] = [known[0]?.[1], known.at(-1)?.[1]]
  const change = a ? ((b - a) / Math.abs(a)) * 100 : 0
  return { ...m, show, values, curve, then: a, now: b, good: m.better && Math.abs(change) >= 1 ? (m.better === 'up') === (b > a) : null }
}).filter((m) => m.now != null))
const key = ref('hrv')
const m = computed(() => items.value.find((i) => i.key === key.value) ?? items.value[0])
const full = (v) => `${m.value.show(v)}${m.value.unit ? ` ${m.value.unit}` : ''}`
const date = (i) => addDays(props.health.start, i)

const months = computed(() => {
  const acc = new Map()
  m.value.values.forEach((v, i) => { if (v == null) return; const k = date(i).slice(0, 7); const a = acc.get(k) ?? [0, 0]; acc.set(k, [a[0] + v, a[1] + 1]) })
  return [...acc].filter(([, a]) => a[1] >= 12).map(([k, a]) => ({ k, v: a[0] / a[1] }))
})
const best = computed(() => (m.value.better && months.value.length > 2 ? months.value.reduce((a, b) => ((m.value.better === 'up') === (b.v > a.v) ? b : a)) : null))

/** Échelle resserrée sur les valeurs courantes, avec des graduations rondes. */
const scale = computed(() => {
  const v = m.value.values.filter((x) => x != null).sort((a, b) => a - b)
  const [lo, hi] = [v[Math.floor(v.length * 0.015)], v[Math.ceil(v.length * 0.985) - 1]]
  const unit = m.value.step ?? 1
  const rough = Math.max(1e-6, (hi - lo) / 4 / unit)
  const power = 10 ** Math.floor(Math.log10(rough))
  const interval = [1, 2, 5, 10].map((k) => k * power).find((k) => k >= rough * 0.8) * unit
  return { min: Math.floor(lo / interval) * interval, max: Math.ceil(hi / interval) * interval, interval }
})
const option = computed(() => ({
  ...base(),
  tooltip: tooltip((all) => {
    const p = all.find((x) => x.seriesName === 'jour') ?? all.find((x) => !x.seriesName.startsWith('_'))
    return p?.value?.[1] == null ? '' : bubble(day(p.value[0]), all.filter((x) => !x.seriesName.startsWith('_') && x.value[1] != null).map((x) => row(x.seriesName === 'jour' ? alpha(m.value.color, 0.6) : m.value.color, x.seriesName === 'jour' ? 'Ce jour-là' : 'Tendance', full(x.value[1]))).join(''))
  }),
  xAxis: timeAxis(props.health.n),
  yAxis: yAxis(m.value.axis ?? ((v) => num(v, m.value.digits ?? 0)), scale.value),
  series: [
    { name: 'jour', type: 'scatter', data: m.value.values.map((v, i) => [date(i), v]).filter((p) => p[1] != null), symbolSize: 5, itemStyle: { color: alpha(m.value.color, 0.32) }, large: false, silent: true },
    ...glow('tendance', m.value.curve.map(([i, v]) => [date(i), v]), m.value.color, { width: 3.4, area: 0.12, smooth: 0.35, pulse: true, z: 5 }),
  ],
}))

// --- calendrier : une colonne par semaine, du lundi au dimanche
const offset = computed(() => (toDate(props.health.start).getDay() + 6) % 7)
const weeks = computed(() => Math.ceil((props.health.n + offset.value) / 7))
const cells = computed(() => {
  const known = m.value.values.filter((v) => v != null).sort((a, b) => a - b)
  const [lo, hi] = [known[Math.floor(known.length * 0.05)], known[Math.floor(known.length * 0.95)]]
  const paint = ramp(['#12213c', m.value.color, '#ffffff'])
  return m.value.values.map((v, i) => {
    if (v == null) return null
    const t = Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1)))
    const c = i + offset.value
    return { i, x: Math.floor(c / 7) * 10, y: (c % 7) * 10, fill: css(paint((m.value.better === 'down' ? 1 - t : t) * 0.76)) }
  }).filter(Boolean)
})
const marks = computed(() => {
  const out = []
  for (let i = 0; i < props.health.n; i++) {
    const [y, mo, d] = date(i).split('-').map(Number)
    if (d === 1 && (mo - 1) % 3 === 0) out.push({ x: ((i + offset.value) / 7) / weeks.value, label: mo === 1 ? y : cap(MONTHS[mo - 1]), year: mo === 1 })
  }
  return out
})
const pointed = ref(null)
function point(e) {
  const r = e.currentTarget.getBoundingClientRect()
  const i = Math.floor(((e.clientX - r.left) / r.width) * weeks.value) * 7 + Math.floor(((e.clientY - r.top) / r.height) * 7) - offset.value
  pointed.value = i >= 0 && i < props.health.n ? i : null
}
const read = computed(() => {
  if (pointed.value == null) return `Plus c'est clair, ${m.value.better ? 'mieux c’est' : 'plus la valeur est haute'}.`
  const d = date(pointed.value)
  const v = m.value.values[pointed.value]
  return `${cap(DAYS[toDate(d).getDay()])} ${day(d)} : ${v == null ? 'pas de mesure' : full(v)}`
})
</script>

<template>
  <HudPanel class="span-12" :style="{ '--accent': m.color }">
    <div class="wrap">
      <ul>
        <li v-for="i in items" :key="i.key">
          <button type="button" :class="{ on: i.key === m.key }" :aria-pressed="i.key === m.key" :style="{ '--c': i.color }" @click="key = i.key">
            <Icon :name="i.icon" :size="19" /><span class="name" :title="i.label">{{ i.short ?? i.label }}</span>
            <Spark class="curve" :points="i.curve.map((p) => p[1])" :height="26" :width="90" :color="i.color" />
            <b class="num">{{ i.show(i.now) }}<small>{{ i.unit }}</small></b>
          </button>
        </li>
      </ul>
      <div class="detail">
        <header>
          <div><p class="eyebrow">{{ m.label }}</p><p class="now num">{{ m.show(m.now) }}<small>{{ m.unit }}</small></p></div>
          <dl class="num small">
            <div><dt>À tes débuts</dt><dd>{{ full(m.then) }}</dd></div>
            <div v-if="m.good != null"><dt>Évolution</dt><dd :class="m.good ? 'up' : 'watch'">{{ m.good ? '▲ en progrès' : '▼ en recul' }}</dd></div>
            <div v-if="best"><dt>Meilleur mois</dt><dd>{{ month(best.k) }}<small>{{ full(best.v) }}</small></dd></div>
          </dl>
          <InfoTip :label="`À propos : ${m.label}`">{{ m.text }} Les points sont les journées, la courbe leur tendance. La valeur affichée est celle de la tendance aujourd'hui.</InfoTip>
        </header>
        <Chart :option="option" :height="270" fill :label="`${m.label} depuis le début`" />
        <div class="scroll">
          <div class="cal">
            <svg :viewBox="`0 0 ${weeks * 10} 70`" role="img" :aria-label="`Calendrier : ${m.label}`" @pointermove="point" @pointerleave="pointed = null">
              <rect v-for="c in cells" :key="c.i" :x="c.x + 0.7" :y="c.y + 0.7" width="8.6" height="8.6" rx="2" :fill="c.fill" :stroke="c.i === pointed ? '#fff' : 'none'" />
            </svg>
            <span v-for="k in marks" :key="k.x" class="mark" :class="{ year: k.year }" :style="{ left: `${k.x * 100}%` }">{{ k.label }}</span>
          </div>
        </div>
        <p class="small muted num">{{ read }}</p>
      </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.wrap { display: grid; grid-template-columns: minmax(330px, 0.42fr) minmax(0, 1fr); gap: 28px; }
ul { list-style: none; margin: 0 0 0 -8px; padding: 0; display: flex; flex-direction: column; justify-content: space-between; gap: 2px; }
button { width: 100%; display: grid; grid-template-columns: 22px 1fr 76px 90px; align-items: center; gap: 10px; padding: 7px 12px; border-radius: 12px; border: 1px solid transparent; background: none; text-align: left; transition: background 0.2s, border-color 0.2s; }
button:hover { background: rgba(126, 203, 255, 0.05); } button.on { background: color-mix(in srgb, var(--c) 13%, transparent); border-color: color-mix(in srgb, var(--c) 50%, transparent); }
button svg:first-child { color: var(--c); } .name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } button b { text-align: right; font-weight: 500; font-size: 17px; white-space: nowrap; }
small { font-size: 12px; color: var(--ink-3); margin-left: 4px; font-weight: 400; }
.detail { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
header { display: flex; align-items: flex-end; gap: 32px; } .now { font-size: 46px; line-height: 1; font-weight: 600; margin-top: 4px; color: color-mix(in srgb, var(--accent) 75%, #fff); text-shadow: 0 0 26px color-mix(in srgb, var(--accent) 60%, transparent); white-space: nowrap; } .now small { font-size: 16px; margin-left: 6px; }
dl { display: flex; flex-wrap: wrap; gap: 6px 26px; margin: 0 auto 2px 0; } dt { color: var(--ink-3); } dd { margin: 0; font-size: 15px; font-weight: 500; }
.scroll { overflow-x: auto; overflow-y: hidden; } .cal { position: relative; padding-bottom: 18px; min-width: 720px; } .cal svg { width: 100%; display: block; }
.mark { position: absolute; bottom: 0; font-size: 12px; color: var(--ink-3); } .mark.year { color: var(--ink); font-weight: 600; }
@media (max-width: 1100px) { .wrap { grid-template-columns: minmax(0, 1fr); } header { flex-wrap: wrap; gap: 14px 24px; } }
@media (max-width: 480px) { button { grid-template-columns: 22px 1fr 56px 84px; gap: 8px; padding: 7px 8px; } }
</style>
