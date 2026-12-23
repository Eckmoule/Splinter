<script setup>
// Radar de forme en 3D : toi maintenant, comparé à toi-même à un autre moment, avec le détail des valeurs dessous
// (replié par défaut sur téléphone).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { day, dayCompact, fixed, num } from '../lib/format'
import { radarScene } from '../scenes/radar'
import CountUp from '../ui/CountUp.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
import Segmented from '../ui/Segmented.vue'
import TierIcon from '../ui/TierIcon.vue'

const props = defineProps({ radar: Object, tiers: Object })
const tier = computed(() => props.tiers && props.tiers.all[props.tiers.today])
const unlocked = computed(() => props.tiers && props.tiers.all[props.tiers.earned])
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
const weights = computed(() => props.radar.axes.map((a) => `${a.label} ${Math.round(100 * a.weight)} %`).join(', '))
const capped = computed(() => props.radar.axes.filter((a) => a.capped).map((a) => a.label).join(', ').replace(/, ([^,]+)$/, ' et $1'))
const show = (i, v) => (props.radar.axes[i].digits ? fixed(v, props.radar.axes[i].digits) : num(v))
const unit = (a) => (a.unit && !a.unit.startsWith('/') ? ` ${a.unit}` : '')
const help = (a, i) => `${a.help}${i != null && now.value.scores[i] > 100 ? ` Note sur l'axe : ${num(now.value.scores[i])}, au-dessus de tes meilleures semaines.` : ''}${a.zero != null ? ` Radar : 0 = ${num(a.zero, a.digits)}, 100 = ${num(a.hundred, a.digits)}${unit(a)}.` : ''}${i != null && a.goal != null ? ` Vers ton objectif : ${num(now.value.goal_scores[i])} sur ${props.radar.top} (objectif : ${num(a.goal, a.digits)}${unit(a)}, poids ${Math.round(100 * a.weight)} %).` : ''}`
/** Écart en vraies unités ; `good` : vrai si c'est mieux (la FC repos compte à l'envers), null si c'est pareil. */
const gaps = computed(() => props.radar.axes.map((a, i) => {
  const [x, y] = [now.value.values[i], other.value.values[i]]
  if (x == null || y == null) return { text: '–', good: null }
  const d = Math.round((x - y) * 10 ** a.digits) / 10 ** a.digits
  return { text: d ? `${d > 0 ? '+' : '−'}${show(i, Math.abs(d))}` : '=', good: d === 0 ? null : (d > 0) !== !!a.lower }
}))
/** Le moment comparé, dans la phrase « comparé … ». */
const against = (date) => (compare.value === 'best' ? `à ton record du ${date(props.radar.best.date)}` : `au ${date(other.value.date)}`)

const phone = window.matchMedia('(max-width: 860px)')
const small = ref(phone.matches)
const open = ref(false)
const onSize = (e) => (small.value = e.matches)

let scene = null
onMounted(() => {
  phone.addEventListener('change', onSize)
  scene = radarScene(stageEl.value, { count: props.radar.axes.length, accent: '#35d7ff', accent2: '#35f0b8' })
  scene.labels(labelEls.value)
  scene.setScores(now.value.scores, 1900)
  scene.setGhost(other.value.scores, COLORS[compare.value])
})
onBeforeUnmount(() => { phone.removeEventListener('change', onSize); scene?.dispose() })
watch(now, (n) => scene?.setScores(n.scores))
watch([compare, other], () => scene?.setGhost(other.value.scores, COLORS[compare.value]))
</script>

<template>
  <div class="radar">
    <div class="hero">
      <div ref="stageEl" class="stage" role="img" :aria-label="`Radar de forme, niveau ${num(now.level, 1)}`">
        <div v-for="(a, i) in radar.axes" :key="a.key" ref="labelEls" class="axis" :class="{ top: now.scores[i] > 100 }" :title="help(a, i)">
          <span>{{ a.label }}</span>
          <b class="num">{{ show(i, now.values[i]) }}<small>{{ a.unit }}</small></b>
          <em v-if="now.scores[i] > 100" class="small">★ mieux que tes meilleures semaines</em>
        </div>
      </div>
      <div class="level">
        <span class="eyebrow">Niveau <InfoTip label="Comment est calculé le niveau">
          Ton niveau mesure le chemin vers ton objectif long terme. Sur chaque axe, <b>0</b> = le niveau de tes 5 % de semaines les plus faibles et <b>{{ radar.top }}</b> = l'objectif<template v-if="radar.goal_label"> ({{ radar.goal_label }})</template>. Le niveau est leur moyenne pondérée : {{ weights }}. Linéaire, un palier tous les 10 points. Les notes de {{ capped }} s'arrêtent à {{ radar.top }} : elles disent ton état du moment et ne remplacent pas l'entraînement.<br><br>
          Le radar, lui, te compare à toi-même : 100 = tes 5 % de meilleures semaines<template v-if="radar.frozen_on"> (échelle figée le {{ day(radar.frozen_on) }} : le passé ne bouge plus)</template>.<br><br>
          Endurance : charge de fond sur 42 jours. Volume et dénivelé : moyenne par semaine sur 6 semaines. VO2max, FC repos, HRV et sommeil : moyennes sur 4 semaines. Rendement : médiane sur 8 semaines. Survole un axe pour son échelle.
        </InfoTip></span>
        <strong class="grad"><CountUp :value="now.level" :ms="1900" /></strong>
        <span class="small muted">ton record : <b>{{ num(radar.best.level) }}</b>, le {{ day(radar.best.date) }}</span>
      </div>
      <a v-if="tier" class="palier" href="#/odyssee" :title="`${tier.who} Palier débloqué avec ton record : ${unlocked.name}.`" :style="{ '--c': tier.color }">
        <span>
          <b>{{ tier.name }}</b>
          <small v-if="tiers.climb" class="faint">{{ tiers.all[tiers.climb.index].name }} à {{ tiers.climb.level }}<template v-if="unlocked !== tier"> · record : {{ unlocked.name }}</template></small>
        </span>
        <TierIcon :tier="tier" :size="56" />
      </a>
      <div class="cmp">
        <span class="small faint"><i :style="{ background: COLORS[compare] }" />Comparé à</span>
        <Segmented v-model="compare" :options="choices" label="Comparer le radar" />
      </div>
    </div>
    <div class="table" :class="{ closed: small && !open }" :style="{ '--ghost': COLORS[compare] }">
      <button v-if="small" type="button" class="fold small" :aria-expanded="open" aria-controls="radar-values" @click="open = !open">
        <span class="ref">En chiffres, comparé {{ against(dayCompact) }}</span><Icon name="chevron" :size="18" />
      </button>
      <p v-else class="ref small faint">Aujourd'hui, comparé {{ against(day) }}</p>
      <ul v-show="open || !small" id="radar-values">
        <li v-for="(a, i) in radar.axes" :key="a.key" :title="help(a)">
          <span class="muted">{{ a.label }}</span>
          <b class="num">{{ show(i, now.values[i]) }} <small>{{ a.unit }}</small></b>
          <span class="was num">avant : {{ show(i, other.values[i]) }}</span>
          <em class="num" :class="gaps[i].good === true ? 'up' : gaps[i].good === false ? 'down' : 'faint'">{{ gaps[i].text }}</em>
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.radar { display: flex; flex-direction: column; gap: 12px; height: 100%; }
.hero { position: relative; flex: 1; min-height: clamp(500px, 58vh, 760px); }
.stage { position: absolute; inset: 0; }
.stage :deep(canvas) { mask-image: radial-gradient(ellipse 68% 64% at 50% 52%, #000 62%, transparent); }
.axis { position: absolute; left: 0; top: 0; display: flex; flex-direction: column; align-items: center; line-height: 1.15; white-space: nowrap; cursor: help; text-shadow: 0 2px 10px #000; padding: 4px 8px; }
.axis span { font-size: 13px; color: var(--ink-2); }
.axis b { font-size: 23px; font-weight: 500; color: var(--ink); }
.axis small { font-size: 12px; font-weight: 400; color: var(--ink-3); margin-left: 3px; }
.axis em { font-style: normal; font-size: 11.5px; color: var(--gold); }
.axis.top b { color: var(--gold); text-shadow: 0 0 16px color-mix(in srgb, var(--gold) 60%, transparent); }
.level { position: absolute; left: 8px; top: 0; display: flex; flex-direction: column; pointer-events: none; }
.level > * { pointer-events: auto; }
.palier { position: absolute; right: 22px; top: 16px; display: flex; align-items: center; gap: 12px; text-decoration: none; }
.palier > span { display: flex; flex-direction: column; align-items: flex-end; line-height: 1.25; }
.palier b { font-size: 19px; font-weight: 500; color: var(--c); text-shadow: 0 0 16px color-mix(in srgb, var(--c) 45%, transparent); }
.palier small { font-size: 12px; }
.level .eyebrow { display: flex; align-items: center; gap: 4px; position: relative; z-index: 1; }
.level strong { font-size: 84px; line-height: 0.95; font-weight: 600; font-stretch: 100%; letter-spacing: -0.02em; }
.cmp { position: absolute; left: 0; right: 0; bottom: 0; display: flex; justify-content: center; align-items: center; gap: 12px; flex-wrap: wrap; }
.cmp i { display: inline-block; width: 18px; height: 3px; border-radius: 3px; margin-right: 8px; vertical-align: middle; box-shadow: 0 0 8px currentColor; }
.table { padding: 12px 16px 14px; border-radius: var(--radius); border: 1px solid var(--line); background: rgba(6, 13, 23, 0.72); }
.table p { margin-bottom: 8px; }
.fold { display: flex; justify-content: space-between; align-items: center; gap: 10px; width: 100%; min-height: 40px; padding: 0; border: 0; background: none; color: var(--ink-2); text-align: left; }
.fold svg { flex: none; transition: transform 0.25s; } .fold[aria-expanded='true'] svg { transform: rotate(90deg); }
.table.closed { padding-top: 2px; padding-bottom: 2px; } .table:not(.closed) .fold { margin: -8px 0 6px; }
.ref::before { content: ''; display: inline-block; width: 14px; height: 3px; border-radius: 3px; margin-right: 8px; vertical-align: middle; background: var(--ghost); box-shadow: 0 0 8px var(--ghost); }
ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px 18px; }
li { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: baseline; gap: 0 8px; cursor: help; min-width: 0; }
li > span:first-child { font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
li b { font-weight: 500; font-size: 18px; text-align: right; white-space: nowrap; }
li small { font-size: 11.5px; color: var(--ink-3); font-weight: 400; }
.was { font-size: 12.5px; color: var(--ink-3); white-space: nowrap; }
li em { font-style: normal; font-size: 13.5px; text-align: right; white-space: nowrap; }
@media (max-width: 1500px) { ul { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 860px) { .hero { min-height: 460px; } .level strong { font-size: 56px; } .palier { gap: 8px; right: 12px; top: 10px; } .palier :deep(.tier) { width: 40px !important; height: 40px !important; } .palier small:last-child { display: none; } .axis b { font-size: 16px; } .axis span { font-size: 11px; } .axis small, .axis em { display: none; } }
@media (max-width: 480px) { ul { grid-template-columns: minmax(0, 1fr); } }
</style>
