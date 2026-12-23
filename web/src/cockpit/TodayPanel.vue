<script setup>
import { computed } from 'vue'
import { dayShort } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import InfoTip from '../ui/InfoTip.vue'
import RingGauge from '../ui/RingGauge.vue'
const props = defineProps({ index: Object })
const tone = computed(() => (props.index.score >= 60 ? ['#35d7ff', '#35f0b8'] : props.index.score >= 40 ? ['#ffa04a', '#ffd56a'] : ['#ff5c6c', '#ffa04a']))
</script>

<template>
  <HudPanel title="Forme du jour" live>
    <template #actions><InfoTip label="Calcul">Moyenne pondérée de cinq signaux, chacun noté sur 100 : HRV (25 %), sommeil (25 %), FC repos (20 %), énergie au réveil (15 %), fraîcheur (15 %). Pour la HRV et la FC repos, 50 correspond à ta normale des 60 derniers jours. Nuit du {{ dayShort(index.date) }}.</InfoTip></template>
    <div class="wrap">
      <RingGauge :value="index.score" :size="186" :from="tone[0]" :to="tone[1]" :label="`Forme du jour : ${index.score} sur 100`">
        <strong><CountUp :value="index.score" /></strong><span class="word">{{ index.label }}</span>
      </RingGauge>
      <ul>
        <li v-for="p in index.parts" :key="p.key" :title="p.detail">
          <span class="muted">{{ p.label }}</span><b class="num">{{ p.value }}</b>
          <i><u :style="{ width: `${p.score}%` }" :class="p.score >= 60 ? 'hi' : p.score >= 35 ? 'mid' : 'lo'" /></i>
        </li>
      </ul>
      <a class="more small" href="#/sante">Le détail dans Santé <Icon name="chevron" :size="15" /></a>
    </div>
  </HudPanel>
</template>

<style scoped>
.wrap { display: flex; flex-direction: column; align-items: center; gap: 16px; }
strong { font-size: 54px; font-weight: 600; line-height: 1; }
.more { display: inline-flex; align-items: center; gap: 3px; padding: 4px 0; color: var(--ink-2); text-decoration: none; }
.more:hover { color: var(--accent); }
.word { font-size: 15px; color: var(--ink-2); }
ul { list-style: none; margin: 0; padding: 0; width: 100%; display: flex; flex-direction: column; gap: 11px; }
li { display: grid; grid-template-columns: 1fr auto; gap: 4px 10px; font-size: 14px; }
b { font-weight: 500; }
i { grid-column: 1 / -1; height: 4px; border-radius: 4px; background: rgba(126, 203, 255, 0.12); overflow: hidden; }
u { display: block; height: 100%; border-radius: inherit; text-decoration: none; transition: width 1.2s cubic-bezier(0.2, 0.8, 0.2, 1); }
.hi { background: linear-gradient(90deg, var(--cyan), var(--mint)); box-shadow: 0 0 8px var(--mint); } .mid { background: linear-gradient(90deg, #4c7dff, var(--cyan)); } .lo { background: linear-gradient(90deg, var(--bad), var(--orange)); }
</style>
