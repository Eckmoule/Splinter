<script setup>
// Une journée heure par heure : FC, stress, Body Battery, sommeil et sorties, avec sa note de récupération.
import { computed, ref, watch } from 'vue'
import { load } from '../lib/api'
import { C, alpha, base, bubble, row, tooltip } from '../lib/charts'
import { addDays, cap, day, duration, hour, num, toDate } from '../lib/format'
import Chart from '../ui/Chart.vue'
import Modal from '../ui/Modal.vue'

const props = defineProps({ date: String, max: String })
const emit = defineEmits(['close', 'go'])
const data = ref(null)
const error = ref('')
watch(() => props.date, async (iso) => {
  data.value = null
  error.value = ''
  try {
    const d = await load(`journee/${iso}`)
    if (iso === props.date) data.value = d
  } catch (e) { error.value = `Journée indisponible (${e.message}).` }
}, { immediate: true })

const WEEKDAYS = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi']
const title = computed(() => cap(`${WEEKDAYS[toDate(props.date).getDay()]} ${day(props.date)}`))
const COLOR = { top: 'var(--mint)', ok: 'var(--blue)', meh: 'var(--orange)', low: 'var(--bad)' }
const SENSOR = { skin_temp_dev_c: 'température', respiration: 'respiration', spo2: 'oxygène', rhr: 'FC repos', hrv_night: 'HRV' }
const STAGES = { deep: ['Profond', '#7d4dff'], light: ['Léger', '#8fb7ff'], rem: ['Paradoxal', '#ff6aa2'], awake: ['Éveil', '#ffd56a'] }
const LEVEL = ['awake', 'rem', 'light', 'deep']

const chips = computed(() => {
  const s = data.value?.summary
  if (!s) return []
  return [
    { label: 'Sommeil', value: s.sleep_s ? duration(s.sleep_s) : '–', note: s.sleep_score != null ? `score ${num(s.sleep_score)}` : '' },
    { label: 'Énergie', value: s.bb_wake != null ? `${num(s.bb_wake)} %` : '–', note: s.bb_low != null ? `au plus bas ${num(s.bb_low)} %` : 'au réveil' },
    { label: 'Stress moyen', value: s.stress_avg != null ? num(s.stress_avg) : '–', note: s.stress_avg == null ? '' : s.stress_avg <= 25 ? 'calme' : s.stress_avg <= 40 ? 'modéré' : 'élevé' },
    { label: 'FC repos', value: s.rhr != null ? `${num(s.rhr)} bpm` : '–', note: s.hrv_night != null ? `HRV ${num(s.hrv_night)} ms` : '' },
    { label: 'Pas', value: s.steps != null ? num(s.steps) : '–', note: s.active_kcal != null ? `${num(s.active_kcal)} kcal actives` : '' },
    { label: 'Minutes actives', value: num((s.moderate_min ?? 0) + (s.vigorous_min ?? 0)), note: s.vigorous_min ? `dont ${num(s.vigorous_min)} intenses` : '' },
  ]
})

const option = computed(() => {
  const d = data.value
  if (!d) return null
  const pts = (arr) => (arr ? arr.map((v, i) => [i * 5 + 2.5, v]) : [])
  const areas = []
  if (d.wake_min != null) areas.push([{ xAxis: Math.max(0, d.bed_min ?? 0), itemStyle: { color: alpha('#7d4dff', 0.16) }, label: { show: true, formatter: 'sommeil', color: '#b79bff', position: 'insideTop' } }, { xAxis: Math.min(1440, d.wake_min) }])
  if (d.next_bed_min != null && d.next_bed_min < 0) areas.push([{ xAxis: 1440 + d.next_bed_min, itemStyle: { color: alpha('#7d4dff', 0.16) } }, { xAxis: 1440 }])
  for (const a of d.activities) areas.push([{ xAxis: a.start, itemStyle: { color: alpha(C.gold, 0.18) }, label: { show: true, formatter: a.run ? `${num(a.km, 1)} km` : 'activité', color: C.gold, position: 'insideTop' } }, { xAxis: Math.min(1440, a.start + a.minutes) }])
  const stages = []
  if (d.night) {
    const from = Math.round((d.night.start_local_ms - Date.parse(`${d.date}T00:00:00Z`)) / 60000)
    for (const [a, b, kind] of d.night.stages) {
      const [x0, x1] = [Math.max(0, from + a), Math.min(1440, from + b)]
      if (x1 > x0) stages.push([x0, x1, LEVEL.indexOf(kind), kind])
    }
  }
  return {
    ...base({ grid: { left: 46, right: 46, top: 26, bottom: stages.length ? 64 : 28 } }),
    tooltip: tooltip((items) => {
      const x = items[0]?.value?.[0]
      if (x == null) return ''
      const lines = items.filter((i) => i.seriesType === 'line' && i.value[1] != null).map((i) => row(i.color, i.seriesName, `${num(i.value[1])}${i.seriesName === 'Cœur' ? ' bpm' : i.seriesName === 'Énergie' ? ' %' : ''}`))
      return bubble(hour(x), lines.join('') || '<span style="opacity:.6">pas de mesure</span>')
    }, { trigger: 'axis' }),
    xAxis: { type: 'value', min: 0, max: 1440, interval: 180, axisLabel: { formatter: (v) => `${v / 60} h`, color: C.ink3 }, splitLine: { show: true, lineStyle: { color: 'rgba(126,203,255,0.07)' } }, axisLine: { show: false }, axisTick: { show: false } },
    yAxis: [
      { type: 'value', min: (v) => Math.max(30, Math.floor((v.min - 5) / 10) * 10), max: (v) => Math.ceil((v.max + 5) / 10) * 10, axisLabel: { color: C.ink3 }, splitLine: { show: false }, name: 'bpm', nameTextStyle: { color: C.ink3 } },
      { type: 'value', min: 0, max: 100, axisLabel: { color: C.ink3 }, splitLine: { show: false } },
    ],
    series: [
      { name: 'Stress', type: 'line', yAxisIndex: 1, data: pts(d.stress), showSymbol: false, step: 'middle', lineStyle: { width: 0 }, areaStyle: { color: alpha('#ffa04a', 0.32) }, color: '#ffa04a', z: 1 },
      { name: 'Énergie', type: 'line', yAxisIndex: 1, data: pts(d.bb), showSymbol: false, smooth: 0.3, lineStyle: { width: 2.4, color: C.mint, shadowColor: C.mint, shadowBlur: 8 }, color: C.mint, z: 3 },
      { name: 'Cœur', type: 'line', data: pts(d.hr), showSymbol: false, smooth: 0.2, lineStyle: { width: 1.6, color: '#ff6aa2' }, color: '#ff6aa2', z: 4, markArea: { silent: true, data: areas } },
      ...(stages.length ? [{
        name: 'Phases', type: 'custom', silent: true, z: 5, data: stages, encode: { x: [0, 1] },
        renderItem: (params, api) => {
          const [x0] = api.coord([api.value(0), 0])
          const [x1] = api.coord([api.value(1), 0])
          const sys = params.coordSys
          return { type: 'rect', shape: { x: x0, y: sys.y + sys.height + 22 + api.value(2) * 7, width: Math.max(1, x1 - x0), height: 6 }, style: { fill: STAGES[stages[params.dataIndex][3]][1] } }
        },
      }] : []),
    ],
  }
})
const signals = computed(() => (data.value?.signals ?? []).map((k) => SENSOR[k]))
</script>

<template>
  <Modal :title="title" wide @close="emit('close')">
    <div class="bar">
      <p v-if="data?.recovery" class="mark"><i :style="{ '--c': COLOR[data.recovery.level] }" /><b>{{ data.recovery.name }}</b><span class="muted num">récupération {{ num(data.recovery.score) }}/100</span></p>
      <span v-else-if="data" class="faint small">Pas assez de mesures pour noter la récupération de ce jour.</span>
      <div class="nav">
        <button type="button" class="btn round" aria-label="Jour précédent" title="Jour précédent" @click="emit('go', addDays(date, -1))"><span aria-hidden="true">‹</span></button>
        <button type="button" class="btn round" aria-label="Jour suivant" title="Jour suivant" :disabled="max && date >= max" @click="emit('go', addDays(date, 1))"><span aria-hidden="true">›</span></button>
      </div>
    </div>
    <p v-if="error" class="down small">{{ error }}</p>
    <template v-else-if="data">
      <ul class="chips">
        <li v-for="c in chips" :key="c.label"><span class="small muted">{{ c.label }}</span><b class="num">{{ c.value }}</b><small class="faint">{{ c.note }}</small></li>
      </ul>
      <p v-if="signals.length" class="signal small">Cette nuit-là, hors de ta normale : {{ signals.join(', ') }}. Un simple signal, pas un avis médical.</p>
      <template v-if="data.hr || data.bb">
        <p class="legend small"><span><i style="background: #ff6aa2" />Cœur</span><span><i style="background: var(--mint)" />Énergie (Body Battery)</span><span><i style="background: #ffa04a; opacity: .6" />Stress</span><span><i style="background: #7d4dff; opacity: .5" />Sommeil</span><span><i style="background: var(--gold); opacity: .5" />Sorties</span>
          <template v-if="data.night"><span v-for="(s, k) in STAGES" :key="k"><i :style="{ background: s[1] }" />{{ s[0] }}</span></template></p>
        <Chart :option="option" :height="340" label="Fréquence cardiaque, stress et Body Battery de la journée" />
      </template>
      <p v-else class="small faint">Les courbes heure par heure de ce jour ne sont pas (encore) disponibles : Garmin les archive après quelques mois, la synchro les récupère peu à peu.</p>
    </template>
    <p v-else class="small faint">Chargement…</p>
  </Modal>
</template>

<style scoped>
.bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.mark { display: flex; align-items: baseline; gap: 4px 12px; flex-wrap: wrap; } .mark b { font-size: 20px; font-weight: 500; }
.mark i { width: 12px; height: 12px; border-radius: 4px; background: var(--c); box-shadow: 0 0 12px var(--c); }
.nav { display: flex; gap: 8px; } .nav span { font-size: 22px; line-height: 1; }
.chips { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; }
.chips li { display: flex; flex-direction: column; padding: 8px 12px; border-radius: 12px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.6); line-height: 1.25; min-width: 0; }
.chips b { font-weight: 500; font-size: 17px; white-space: nowrap; } .chips small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.signal { color: #ff8aa8; }
.legend { display: flex; gap: 4px 14px; flex-wrap: wrap; color: var(--ink-2); margin: 0; }
.legend i { display: inline-block; width: 12px; height: 8px; border-radius: 3px; margin-right: 6px; vertical-align: middle; }
@media (max-width: 860px) { .chips { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
