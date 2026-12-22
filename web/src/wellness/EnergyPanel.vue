<script setup>
// Réservoir d'énergie : la Body Battery rechargée la nuit, dépensée le jour, le bilan des semaines, et ce qui la vide.
import { computed } from 'vue'
import { C, alpha, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { dayShort, num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ energy: Object })
const option = computed(() => {
  const days = props.energy.days
  return {
    ...base({ grid: { left: 0, right: 8, top: 16, bottom: 0, containLabel: true } }),
    tooltip: tooltip((items) => {
      const d = days[items[0]?.dataIndex]
      if (!d) return ''
      return bubble(dayShort(d.date), [
        row(C.mint, 'Rechargée la nuit', d.charged != null ? `+${num(d.charged)}` : '–'),
        row(C.orange, 'Dépensée dans la journée', d.spent != null ? `−${num(d.spent)}` : '–'),
        row('#ffffff', 'Au réveil', d.wake != null ? `${num(d.wake)} %` : '–'),
      ].join(''))
    }, { trigger: 'axis' }),
    xAxis: { type: 'category', data: days.map((d) => d.date), axisLabel: { color: C.ink3, formatter: (v) => dayShort(v), interval: 6, hideOverlap: true }, axisLine: { show: false }, axisTick: { show: false } },
    yAxis: yAxis((v) => (v > 0 ? `+${num(v)}` : num(v)), { min: -100, max: 100, interval: 50, splitLine: { show: true, lineStyle: { color: 'rgba(126,203,255,0.07)' } } }),
    series: [
      { name: 'Rechargée', type: 'bar', stack: 'e', data: days.map((d) => d.charged), barWidth: '62%', itemStyle: { color: alpha(C.mint, 0.85), borderRadius: [3, 3, 0, 0] } },
      { name: 'Dépensée', type: 'bar', stack: 'e', data: days.map((d) => (d.spent == null ? null : -d.spent)), itemStyle: { color: alpha(C.orange, 0.8), borderRadius: [0, 0, 3, 3] } },
      { name: 'Au réveil', type: 'line', data: days.map((d) => d.wake), showSymbol: false, smooth: 0.3, connectNulls: true, lineStyle: { width: 2, color: '#ffffff', opacity: 0.75 }, color: '#ffffff', z: 5 },
    ],
  }
})
const weeks = computed(() => props.energy.weeks.slice(-6).map((w) => ({ ...w, balance: w.charged - w.spent })))
const CAUSES = [
  ['stress_high', 'Stress moyen à élevé', '#ff5c6c'], ['stress_low', 'Stress léger', '#ffa04a'], ['calm', 'Éveillé et calme', '#8fb7ff'],
  ['motion', 'En mouvement (marche, trajets…)', '#a488ff'], ['activity', 'Tes sorties et activités', '#35f0b8'],
]
const causes = computed(() => {
  const c = props.energy.causes
  if (!c) return null
  const rows = CAUSES.map(([key, label, color]) => ({ key, label, color, value: c[key], pct: (100 * c[key]) / c.total }))
  const ratio = c.activity ? (c.stress_high + c.stress_low) / c.activity : null
  return { rows, days: c.days, ratio }
})
</script>

<template>
  <HudPanel title="Réservoir d'énergie" subtitle="Ta Body Battery : rechargée la nuit (vert), dépensée le jour (orange), et ton niveau au réveil" :delay="80">
    <template #actions>
      <InfoTip label="D'où viennent ces chiffres">La recharge est celle que ta montre mesure pendant le sommeil ; la dépense, ce que la journée a pris entre ton réveil et ton coucher (les petites recharges de la journée déduites). Le bilan d'une semaine est donc l'écart entre ton niveau au coucher en fin et en début de semaine.<br><br>Pour savoir ce qui vide le réservoir, chaque baisse de 5 minutes est attribuée à une activité enregistrée, sinon au stress mesuré à ce moment-là (léger de 26 à 50, moyen à élevé au-delà). Quand la montre ne peut pas mesurer le stress, c'est que tu bougeais.</InfoTip>
    </template>
    <Chart :option="option" :height="230" label="Body Battery rechargée et dépensée chaque jour, sur 8 semaines" />
    <div class="foot">
      <div>
        <h4 class="small muted">Bilan des dernières semaines</h4>
        <ul class="weeks">
          <li v-for="w in weeks" :key="w.monday"><span class="small faint">sem. du {{ dayShort(w.monday) }}</span><b class="num" :class="w.balance >= 0 ? 'up' : 'watch'">{{ signed(w.balance) }}</b><small class="faint num">+{{ num(w.charged) }} / −{{ num(w.spent) }}</small></li>
        </ul>
      </div>
      <div v-if="causes">
        <h4 class="small muted">Ce qui vide ta batterie ({{ causes.days }} derniers jours mesurés)</h4>
        <div class="drain"><i v-for="r in causes.rows" :key="r.key" :style="{ flex: r.value, background: r.color }" :title="`${r.label} : ${num(r.pct)} %`" /></div>
        <ul class="causes small">
          <li v-for="r in causes.rows" :key="r.key"><i :style="{ background: r.color }" />{{ r.label }}<b class="num">{{ num(r.pct) }} %</b></li>
        </ul>
        <p v-if="causes.ratio && causes.ratio >= 1.5" class="small muted">Le stress lui coûte {{ num(causes.ratio, causes.ratio < 10 ? 1 : 0) }} fois plus que tes sorties.</p>
        <p v-else-if="causes.ratio && causes.ratio <= 0.67" class="small muted">Tes sorties lui coûtent plus que le stress : une fatigue saine.</p>
      </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.foot { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px; }
h4 { margin: 0 0 8px; font-weight: 400; }
.weeks { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.weeks li { display: flex; flex-direction: column; line-height: 1.25; }
.weeks b { font-size: 19px; font-weight: 500; }
.drain { display: flex; gap: 3px; height: 12px; border-radius: 6px; overflow: hidden; margin-bottom: 10px; }
.drain i { display: block; min-width: 3px; }
.causes { list-style: none; margin: 0 0 6px; padding: 0; display: flex; flex-direction: column; gap: 5px; color: var(--ink-2); }
.causes li { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 8px; }
.causes i { width: 10px; height: 10px; border-radius: 3px; }
.causes b { font-weight: 500; color: var(--ink); }
@media (max-width: 860px) { .foot { grid-template-columns: 1fr; } }
</style>
