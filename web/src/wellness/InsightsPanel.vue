<script setup>
// Ce qui t'aide, ce qui te nuit : tes habitudes comparées à leur contraire, seulement quand l'écart est net.
import { computed } from 'vue'
import { num, signed } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import InfoTip from '../ui/InfoTip.vue'

const props = defineProps({ insights: Array })
const unit = (f) => (f.unit === 'points' && Math.abs(f.effect) < 2 ? 'point' : f.unit)
const effect = (f) => `${signed(f.effect, Math.abs(f.effect) < 10 && !Number.isInteger(f.effect) ? 1 : 0)} ${unit(f)} ${f.what}`
const sure = (t) => (t >= 6 ? { dots: 3, text: 'très net' } : t >= 4 ? { dots: 2, text: 'net' } : { dots: 1, text: 'probable' })
/** Une carte par habitude (ses constats du même côté regroupés), la plus nette en premier. */
function group(list) {
  const cards = new Map()
  for (const f of list) {
    const k = `${f.cause}|${f.versus}`
    if (!cards.has(k)) cards.set(k, { key: f.key, cause: f.cause, versus: f.versus, n: f.n, effects: [] })
    cards.get(k).effects.push(f)
  }
  return [...cards.values()]
}
const columns = computed(() => [
  { key: 'good', title: "Ce qui t'aide", items: group(props.insights.filter((f) => f.good)) },
  { key: 'bad', title: 'Ce qui te nuit', items: group(props.insights.filter((f) => !f.good)) },
])
</script>

<template>
  <HudPanel class="span-12" title="Ce qui t'aide, ce qui te nuit" subtitle="Tes habitudes comparées à leur contraire, sur ta nuit ou ton lendemain" :delay="80">
    <template #actions>
      <InfoTip label="Comment sont trouvés ces constats">
        Pour chaque habitude, les jours où tu l'as eue sont comparés aux jours où tu as fait le contraire, sur tout ton historique.
        Seuls les écarts nets sont gardés : au moins 12 jours de chaque côté, et une différence bien plus grande que le hasard (test de Welch, t ≥ 2,5).
        Ce sont des corrélations : elles montrent ce qui va ensemble chez toi, pas forcément ce qui cause quoi.
      </InfoTip>
    </template>
    <div v-if="insights.length" class="cols">
      <section v-for="c in columns" :key="c.key" :class="c.key">
        <h4>{{ c.title }}</h4>
        <ul v-if="c.items.length">
          <li v-for="g in c.items" :key="g.key">
            <p class="cause">{{ g.cause }}</p>
            <p v-for="f in g.effects" :key="f.key" class="effect num">{{ effect(f) }}
              <span class="sure small" :title="`Écart ${sure(f.strength).text} (t = ${num(f.strength, 1)})`"><i v-for="k in 3" :key="k" :class="{ on: k <= sure(f.strength).dots }" />{{ sure(f.strength).text }}</span></p>
            <p class="small faint">{{ g.versus }} · {{ num(g.n[0]) }} jours contre {{ num(g.n[1]) }}</p>
          </li>
        </ul>
        <p v-else class="small faint">Rien de net pour l'instant.</p>
      </section>
    </div>
    <p v-else class="small faint">Pas encore assez de jours pour dégager des constats nets. Ils apparaîtront avec le temps.</p>
  </HudPanel>
</template>

<style scoped>
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; }
h4 { margin: 0 0 10px; font-size: 15px; font-weight: 500; }
.good h4 { color: var(--mint); } .bad h4 { color: var(--orange); }
ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
li { padding: 10px 14px; border-radius: 12px; border: 1px solid var(--line); border-left: 3px solid var(--c); background: rgba(6, 13, 23, 0.6); }
.good li { --c: var(--mint); } .bad li { --c: var(--orange); }
p { margin: 0; }
.cause { color: var(--ink-2); }
.effect { font-size: 19px; font-weight: 500; color: color-mix(in srgb, var(--c) 70%, #fff); margin: 2px 0; }
.effect + .small { margin-top: 4px; }
.sure { color: var(--ink-3); font-weight: 400; }
.sure { display: inline-flex; align-items: center; gap: 3px; margin-left: 8px; white-space: nowrap; }
.sure i { width: 6px; height: 6px; border-radius: 50%; background: var(--line-2); } .sure i.on { background: var(--c); box-shadow: 0 0 6px var(--c); }
.sure i:last-of-type { margin-right: 4px; }
@media (max-width: 860px) { .cols { grid-template-columns: 1fr; } .effect { font-size: 16px; } }
</style>
