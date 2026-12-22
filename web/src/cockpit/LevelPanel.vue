<script setup>
// Courbe du niveau jour par jour (1 mois, 6 mois ou 1 an), écart avec le point de départ, palier du jour et record.
import { computed, ref } from 'vue'
import { C, alpha, base, dateTip, fade, timeAxis, yAxis } from '../lib/charts'
import { day, dayShort, num, signed } from '../lib/format'
import Chart from '../ui/Chart.vue'
import HudPanel from '../ui/HudPanel.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ levels: Array, tiers: Object })
const span = ref(30)
const choices = [{ id: 30, label: '1 mois' }, { id: 182, label: '6 mois' }, { id: 365, label: '1 an' }]
const shown = computed(() => props.levels.slice(-span.value))
const start = computed(() => shown.value[0])
const gain = computed(() => shown.value.at(-1)[1] - start.value[1])
const today = computed(() => props.tiers.all[props.tiers.today])
const earned = computed(() => props.tiers.all[props.tiers.earned])
const climb = computed(() => props.tiers.climb && props.tiers.all[props.tiers.climb.index])

const option = computed(() => {
  const values = shown.value.map((p) => p[1])
  const lo = Math.max(0, Math.floor((Math.min(...values) - 4) / 10) * 10)
  const hi = Math.ceil((Math.max(...values) + 4) / 10) * 10
  const steps = props.tiers.all.filter((t) => t.level > lo && t.level < hi)
  return {
    ...base({ grid: { left: 0, right: 74, top: 12, bottom: 0, containLabel: true } }),
    tooltip: dateTip((v) => num(v, 1)),
    xAxis: timeAxis(span.value),
    yAxis: yAxis((v) => num(v), { min: lo, max: hi, interval: 10, splitLine: { show: false } }),
    series: [{
      name: 'Niveau', type: 'line', data: shown.value, showSymbol: false, smooth: 0.3, z: 3, color: C.mint,
      lineStyle: { width: 2.6, color: C.mint, shadowColor: C.mint, shadowBlur: 12 }, areaStyle: { color: fade(C.mint, 0.22) },
      emphasis: { disabled: true },
      markLine: {
        silent: true, symbol: 'none',
        data: [
          ...steps.map((t) => ({ yAxis: t.level, lineStyle: { color: alpha(t.color, 0.45), type: [2, 4], width: 1 }, label: { formatter: `${t.name} · ${t.level}`, color: t.color, position: 'end', fontSize: 11.5 } })),
          { yAxis: start.value[1], lineStyle: { color: alpha('#ffffff', 0.5), type: [6, 4], width: 1.2 }, label: { formatter: 'départ', color: C.ink2, position: 'insideStartTop', fontSize: 11.5 } },
        ],
      },
    }],
  }
})
</script>

<template>
  <HudPanel title="Ton niveau" :subtitle="`Jour par jour, comparé au ${day(start[0])}`" :delay="80">
    <template #actions><Segmented v-model="span" :options="choices" label="Période affichée" /></template>
    <div class="head">
      <div>
        <strong class="num">{{ num(shown.at(-1)[1], 1) }}</strong>
        <span class="num" :class="gain > 0.5 ? 'up' : gain < -0.5 ? 'down' : 'faint'">{{ signed(gain, 1) }} depuis le {{ dayShort(start[0]) }}</span>
      </div>
    </div>
    <div class="chart"><Chart :option="option" :height="200" fill label="Évolution de ton niveau jour par jour" /></div>
    <p class="small muted">
      Palier du jour : <b :style="{ color: today.color }">{{ today.name }}</b><template v-if="climb">, prochain : <b :style="{ color: climb.color }">{{ climb.name }}</b> à {{ tiers.climb.level }} (encore {{ num(tiers.climb.gap, 1) }}).</template><template v-else>.</template>
      Record : <b :style="{ color: earned.color }">{{ earned.name }}</b>, {{ num(tiers.record.level, 1) }} le {{ day(tiers.record.date) }}.
    </p>
  </HudPanel>
</template>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap; }
.head > div:first-child { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
strong { font-size: 44px; font-weight: 600; line-height: 1; }
.tier { display: flex; align-items: center; gap: 10px; }
.tier span { display: flex; flex-direction: column; line-height: 1.2; }
.tier b { font-size: 18px; font-weight: 500; }
.chart { flex: 1; display: flex; flex-direction: column; }
b { font-weight: 500; }
</style>
