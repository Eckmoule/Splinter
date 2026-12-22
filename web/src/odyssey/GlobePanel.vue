<script setup>
// Rayon d'action : la distance cumulée, en ligne droite depuis chez toi, posée sur le globe.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { num } from '../lib/format'
import { onceVisible } from '../lib/motion'
import { globeScene } from '../scenes/globe'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ reach: Object })
const TINT = ['#35f0b8', '#a488ff']
const zones = computed(() => [
  { key: 'runs', label: 'En courant', tint: TINT[0], ...props.reach.runs }, { key: 'steps', label: 'Avec tous tes pas', tint: TINT[1], ...props.reach.steps },
])
const pins = computed(() => [
  { name: 'Chez toi', lat: props.reach.home.lat, lon: props.reach.home.lon, home: true },
  ...zones.value.flatMap((z) => [z.last && { ...z.last, tint: z.tint, done: true }, z.next && { ...z.next, tint: z.tint }]).filter(Boolean),
])
const el = ref(null)
const pinEls = ref([])
let scene = null
let stop = () => {}
onMounted(() => {
  stop = onceVisible(el.value, () => {
    scene = globeScene(el.value, { home: props.reach.home, zones: zones.value.map((z) => ({ km: z.km, tint: z.tint, city: z.last })) })
    pins.value.forEach((p, i) => scene.pin(pinEls.value[i], p.lat, p.lon))
    scene.expand()
  }, 0.1)
})
onBeforeUnmount(() => { stop(); scene?.dispose() })
</script>

<template>
  <HudPanel title="Rayon d'action" subtitle="Ta distance cumulée, en ligne droite depuis chez toi" flush>
    <div class="wrap">
      <div ref="el" class="stage" role="img" :aria-label="`En courant : ${num(reach.runs.km)} km ; avec tous tes pas : ${num(reach.steps.km)} km`">
        <span v-for="p in pins" :key="p.name" ref="pinEls" class="pin small" :class="{ home: p.home, done: p.done }" :style="{ '--c': p.tint ?? '#fff' }"><i />{{ p.name }}</span>
      </div>
      <div class="txt">
        <div v-for="z in zones" :key="z.key" :style="{ '--c': z.tint }">
          <span class="small muted"><i />{{ z.label }}</span>
          <strong><CountUp :value="z.km" :ms="2600" /><small>km</small></strong>
          <p v-if="z.last">Tu as dépassé <b>{{ z.last.name }}</b>.</p>
          <p v-if="z.next" class="small faint">Prochaine étape : {{ z.next.name }}, encore {{ num(z.next.km - z.km) }} km.</p>
        </div>
      </div>
    </div>
  </HudPanel>
</template>

<style scoped>
.wrap { display: grid; grid-template-columns: minmax(230px, 1fr) minmax(0, 1.7fr); align-items: center; min-height: 480px; flex: 1; }
.stage { position: relative; align-self: stretch; min-height: 420px; touch-action: pan-y; order: 2; }
.stage :deep(canvas) { mask-image: linear-gradient(90deg, transparent, #000 12%); }
.pin { position: absolute; left: 0; top: 0; white-space: nowrap; pointer-events: none; text-shadow: 0 1px 6px #000, 0 0 3px #000; padding-top: 24px; color: var(--ink-3); transition: opacity 0.3s; }
.pin i { position: absolute; left: 50%; top: 50%; width: 7px; height: 7px; margin: -4px; border-radius: 50%; border: 1.5px solid var(--c); }
.pin.done { color: var(--ink); font-weight: 500; } .pin.done i { background: var(--c); box-shadow: 0 0 12px var(--c); }
.pin.home { color: #fff; font-weight: 600; }
.txt { padding: 76px 0 24px 24px; display: flex; flex-direction: column; gap: 26px; }
.txt .small i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 8px; background: var(--c); box-shadow: 0 0 12px var(--c); }
strong { display: block; font-size: 46px; line-height: 1.1; font-weight: 500; color: var(--c); text-shadow: 0 0 30px color-mix(in srgb, var(--c) 50%, transparent); }
small { font-size: 17px; color: var(--ink-3); margin-left: 7px; font-weight: 400; }
p b { font-weight: 600; }
@media (max-width: 860px) { .wrap { grid-template-columns: minmax(0, 1fr); padding-top: 64px; } .stage { min-height: 330px; order: 0; } .txt { padding: 10px 18px 20px; gap: 14px; } strong { font-size: 36px; } }
@media (max-width: 560px) { .wrap { padding-top: 0; } }
</style>
