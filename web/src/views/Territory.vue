<script setup>
// Tout le terrain couvert : carte de chaleur, conquête case par case, lieux, meilleures explorations.
import { computed, ref } from 'vue'
import { C, base, bubble, row, tooltip, yAxis } from '../lib/charts'
import { usePage } from '../lib/api'
import { MONTHS, day, month, num, plural } from '../lib/format'
import TerritoryMap from '../territory/TerritoryMap.vue'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import PageState from '../ui/PageState.vue'

const { data, error } = usePage('territoire')
const map = ref(null)
const growth = computed(() => data.value.cells.timeline.map(([m, total], i, all) => ({ month: m, total, fresh: total - (all[i - 1]?.[1] ?? 0) })))
const option = computed(() => ({
  ...base(),
  tooltip: tooltip((items) => { const g = growth.value[items[0].dataIndex]; return bubble(month(`${g.month}-01`), row(C.orange, 'Nouvelles cases', num(g.fresh)) + row(C.gold, 'Total', num(g.total))) }, { axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(126,220,255,.06)' } } }),
  xAxis: { type: 'category', data: growth.value.map((g) => g.month), axisTick: { show: false }, axisLine: { lineStyle: { color: C.axis } },
    axisLabel: { color: C.ink3, hideOverlap: true, formatter: (v) => { const [y, m] = v.split('-'); return m === '01' ? `{y|${y}}` : MONTHS[m - 1] }, rich: { y: { color: C.ink, fontWeight: 600, fontSize: 13 } } } },
  yAxis: yAxis((v) => num(v), { splitNumber: 3 }),
  series: [{ type: 'bar', data: growth.value.map((g) => g.fresh), barWidth: '58%', itemStyle: { borderRadius: [6, 6, 0, 0], color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#ffc44d' }, { offset: 1, color: 'rgba(255,74,96,.35)' }] } } }],
}))
const top = computed(() => Math.max(...data.value.best_explorer.map((b) => b.new)))
</script>

<template>
  <div>
    <PageState v-if="!data" :error="error" />
    <div v-else class="page">
      <TerritoryMap ref="map" :data="data" />
      <HudPanel class="span-6" title="Cases conquises par mois" subtitle="Une case compte la première fois que tu y passes">
        <Chart :option="option" :height="260" fill label="Nouvelles cases par mois" />
      </HudPanel>
      <HudPanel class="span-3" title="Meilleures explorations" :delay="60">
        <ol>
          <li v-for="b in data.best_explorer" :key="b.id"><a :href="`#/missions/${b.id}`"><span>{{ b.name }}<small class="faint">{{ day(b.date) }}</small></span><b class="num">+{{ num(b.new) }}</b><i :style="{ '--w': b.new / top }" /></a></li>
        </ol>
        <p class="small faint">Les courses loin de chez toi ouvrent le plus de terrain.</p>
      </HudPanel>
      <HudPanel class="span-3" title="Tes lieux" :subtitle="plural(data.places.length, 'lieu', 'lieux')" :delay="120">
        <ul>
          <li v-for="p in data.places" :key="p.name"><button type="button" :title="`Voir ${p.name} sur la carte`" @click="map.visit(p.bbox)"><span>{{ p.name }}<small class="faint num">{{ num(p.km) }} km · {{ num(p.d_plus) }} m D+</small></span><b class="num">{{ p.count }}</b></button></li>
        </ul>
      </HudPanel>
    </div>
  </div>
</template>

<style scoped>
ol, ul { list-style: none; margin: 0 -8px; padding: 0; display: flex; flex-direction: column; gap: 2px; }
ul { max-height: 300px; overflow-y: auto; }
a, button { position: relative; display: flex; justify-content: space-between; align-items: center; gap: 12px; width: 100%; padding: 7px 10px; border: 0; border-radius: 10px; background: none; text-align: left; text-decoration: none; line-height: 1.3; }
a:hover, button:hover { background: color-mix(in srgb, var(--accent) 14%, transparent); }
small { display: block; font-size: 12.5px; } b { font-weight: 500; font-size: 18px; color: var(--accent-2); }
ol i { position: absolute; left: 10px; bottom: 2px; height: 2px; width: calc((100% - 20px) * var(--w)); border-radius: 2px; background: linear-gradient(90deg, var(--accent), var(--accent-2)); opacity: 0.8; }
ol li { padding-bottom: 3px; }
</style>
