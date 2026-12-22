<script setup>
// La pizzeria : les calories brûlées en activité, une pile de pizzas par mois, une rangée par année.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { MONTHS, cap, month, num, plural } from '../lib/format'
import { onceVisible } from '../lib/motion'
import { pizzaScene } from '../scenes/pizza'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ pizzas: Object })
const el = ref(null)
const monthEls = ref([])
const yearEls = ref([])
const picked = ref(null)
const years = computed(() => [...new Set(props.pizzas.months.map((m) => m.month.slice(0, 4)))].sort())
const shown = computed(() => (picked.value == null ? null : props.pizzas.months[picked.value]))
const best = computed(() => props.pizzas.months.find((m) => m.month === props.pizzas.best))
const perMonth = computed(() => props.pizzas.total / Math.max(1, props.pizzas.months.length))

let scene = null
let stop = () => {}
onMounted(() => {
  stop = onceVisible(el.value, () => {
    scene = pizzaScene(el.value, { months: props.pizzas.months, onPick: (i) => (picked.value = i) })
    scene.labels(monthEls.value, yearEls.value)
    scene.grow()
  }, 0.1)
})
onBeforeUnmount(() => { stop(); scene?.dispose() })
</script>

<template>
  <HudPanel title="La pizzeria" :subtitle="`Tes calories brûlées en activité, en pizzas de ${num(pizzas.kcal_per_pizza)} kcal. Une pile par mois`" flush>
    <template #actions>
      <InfoTip label="D'où viennent les calories">Les calories actives de ta montre : tout ce que tu brûles en bougeant, au-delà de ce que ton corps dépense au repos. Course, marche, vélo et vie de tous les jours comprises. Une pizza entière compte {{ num(pizzas.kcal_per_pizza) }} kcal ; la dernière part de chaque pile est entamée selon le reste.</InfoTip>
    </template>
    <div ref="el" class="stage" role="img" :aria-label="`${num(pizzas.total)} pizzas brûlées depuis le début, une pile par mois`">
      <span v-for="m in MONTHS" :key="m" ref="monthEls" class="label small">{{ m }}</span>
      <span v-for="y in years" :key="y" ref="yearEls" class="label year num">{{ y }}</span>
      <div class="total">
        <strong class="num">{{ num(pizzas.total) }}</strong>
        <span class="small muted">pizzas brûlées depuis le début</span>
        <span class="small faint">soit {{ num(perMonth, 1) }} par mois en moyenne<template v-if="best"> · record : {{ month(best.month) }}, {{ num(best.pizzas, 1) }}</template></span>
      </div>
    </div>
    <div class="foot">
      <p v-if="shown" class="info num">
        <b>{{ cap(month(shown.month)) }}</b> · {{ num(shown.pizzas, 1) }} pizzas · {{ num(shown.kcal) }} kcal actives
        <br>{{ plural(shown.runs, 'sortie') }} de course<template v-if="shown.runs"> · {{ num(shown.km, 1) }} km, soit {{ num(shown.run_pizzas, 1) }} pizzas à elles seules</template>
      </p>
      <p v-else class="small faint info">Survole une pile pour le détail du mois.</p>
    </div>
  </HudPanel>
</template>

<style scoped>
.stage { position: relative; height: clamp(440px, 52vh, 640px); }
.label { position: absolute; left: 0; top: 0; color: var(--ink-2); pointer-events: none; text-shadow: 0 1px 6px #000; }
.year { color: #ffcf8a; font-size: 15px; }
.total { position: absolute; left: 22px; bottom: 16px; display: flex; flex-direction: column; pointer-events: none; }
.total strong { font-size: 52px; font-weight: 600; line-height: 1; color: #ffc46a; text-shadow: 0 0 26px rgba(255, 170, 70, 0.5); }
.foot { position: absolute; left: 20px; right: 20px; bottom: 16px; display: flex; justify-content: flex-end; pointer-events: none; }
.info { text-align: right; } .info b { font-weight: 500; }
@media (max-width: 860px) { .stage { height: 380px; } .total { bottom: 8px; } .total strong { font-size: 36px; } .foot { position: static; padding: 0 18px 16px; justify-content: flex-start; } .info { text-align: left; min-height: 3em; } }
</style>
