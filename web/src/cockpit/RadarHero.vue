<script setup>
// Radar de forme en 3D : toi maintenant, comparé à toi-même à un autre moment.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { day, fixed, num } from '../lib/format'
import { radarScene } from '../scenes/radar'
import CountUp from '../ui/CountUp.vue'
import InfoTip from '../ui/InfoTip.vue'
import Segmented from '../ui/Segmented.vue'

const props = defineProps({ radar: Object })
const stageEl = ref(null)
const labelEls = ref([])
const compare = ref('year')
const COLORS = { month: '#8fb7ff', year: '#b79bff', best: '#ffd56a' }
const choices = computed(() => [
  { id: 'month', label: 'Il y a 1 mois' },
  ...(props.radar.marks.year ? [{ id: 'year', label: 'Il y a 1 an' }] : []),
  { id: 'best', label: 'Ton record' },
])
const other = computed(() => (compare.value === 'best' ? props.radar.best : props.radar.marks[compare.value]))
const now = computed(() => props.radar.marks.now)
const show = (i) => (props.radar.axes[i].digits ? fixed(now.value.values[i], props.radar.axes[i].digits) : num(now.value.values[i]))
const gap = (i) => Math.round(now.value.scores[i] - other.value.scores[i])

let scene = null
onMounted(() => {
  scene = radarScene(stageEl.value, { count: props.radar.axes.length, accent: '#35d7ff', accent2: '#35f0b8' })
  scene.labels(labelEls.value)
  scene.setScores(now.value.scores, 1900)
  scene.setGhost(other.value.scores, COLORS[compare.value])
})
onBeforeUnmount(() => scene?.dispose())
watch(now, (n) => scene?.setScores(n.scores))
watch([compare, other], () => scene?.setGhost(other.value.scores, COLORS[compare.value]))
</script>

<template>
  <div class="hero">
    <div ref="stageEl" class="stage" role="img" :aria-label="`Radar de forme, niveau ${now.level} sur 100`">
      <div v-for="(a, i) in radar.axes" :key="a.key" ref="labelEls" class="axis" :title="a.help">
        <span>{{ a.label }}</span>
        <b class="num">{{ show(i) }}<small>{{ a.unit }}</small></b>
        <em class="num" :class="gap(i) > 2 ? 'up' : gap(i) < -2 ? 'down' : 'faint'">{{ gap(i) > 0 ? '▲' : gap(i) < 0 ? '▼' : '=' }} {{ Math.abs(gap(i)) }}</em>
      </div>
    </div>
    <div class="level">
      <span class="eyebrow">Niveau <InfoTip label="Comment lire le radar">Chaque axe te compare à toi-même : 0 = ta pire période, 100 = ta meilleure depuis le début. Le niveau est la moyenne des huit axes. Survole un axe pour sa définition.</InfoTip></span>
      <strong class="grad"><CountUp :value="now.level" :ms="1900" /></strong>
      <span class="small muted">ton record : <b>{{ num(radar.best.level) }}</b>, le {{ day(radar.best.date) }}</span>
    </div>
    <div class="cmp">
      <span class="small faint"><i :style="{ background: COLORS[compare] }" />Comparé à</span>
      <Segmented v-model="compare" :options="choices" label="Comparer le radar" />
    </div>
  </div>
</template>

<style scoped>
.hero { position: relative; height: 100%; min-height: clamp(520px, 64vh, 820px); }
.stage { position: absolute; inset: 0; }
.stage :deep(canvas) { mask-image: radial-gradient(ellipse 68% 64% at 50% 52%, #000 62%, transparent); }
.axis { position: absolute; left: 0; top: 0; display: flex; flex-direction: column; align-items: center; line-height: 1.15; white-space: nowrap; cursor: help; text-shadow: 0 2px 10px #000; padding: 4px 8px; }
.axis span { font-size: 13px; color: var(--ink-2); }
.axis b { font-size: 23px; font-weight: 500; color: var(--ink); }
.axis small { font-size: 12px; font-weight: 400; color: var(--ink-3); margin-left: 3px; }
.axis em { font-style: normal; font-size: 12px; }
.level { position: absolute; left: 8px; top: 0; display: flex; flex-direction: column; pointer-events: none; }
.level > * { pointer-events: auto; }
.level .eyebrow { display: flex; align-items: center; gap: 4px; }
.level strong { font-size: 84px; line-height: 0.95; font-weight: 600; font-stretch: 100%; letter-spacing: -0.02em; }
.cmp { position: absolute; left: 0; right: 0; bottom: 0; display: flex; justify-content: center; align-items: center; gap: 12px; flex-wrap: wrap; }
.cmp i { display: inline-block; width: 18px; height: 3px; border-radius: 3px; margin-right: 8px; vertical-align: middle; box-shadow: 0 0 8px currentColor; }
@media (max-width: 860px) { .hero { min-height: 480px; } .level strong { font-size: 56px; } .axis b { font-size: 16px; } .axis span { font-size: 11px; } .axis small { display: none; } }
</style>
