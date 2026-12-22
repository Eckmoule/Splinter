<script setup>
// Paliers : ceux qui approchent, puis toutes les médailles déjà gagnées (de la plus récente à la première).
import { day, num } from '../lib/format'
import { go } from '../lib/router'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'

defineProps({ milestones: Object })
const TINT = { distance: 'cyan', denivele: 'orange', temps: 'blue', sorties: 'mint', pas: 'violet', premiere: 'gold', serie: 'rose' }
const UNIT = { distance: 'km', denivele: 'm', temps: 'h', sorties: 'sorties', pas: 'pas' }
</script>

<template>
  <HudPanel title="Paliers" :subtitle="`${milestones.done.length} médailles gagnées`">
    <div class="next">
      <div v-for="m in milestones.next" :key="m.title" :style="{ '--c': `var(--${TINT[m.family] ?? 'cyan'})` }">
        <span class="row"><Icon :name="m.icon" :size="18" /><b>{{ m.title }}</b></span>
        <i><u :style="{ width: `${m.progress}%` }" /></i>
        <span class="small faint num">encore {{ num(m.left) }} {{ UNIT[m.family] ?? '' }}</span>
      </div>
    </div>
    <ul tabindex="0" aria-label="Médailles gagnées">
      <li v-for="(m, i) in milestones.done" :key="m.title + m.date" :style="{ '--c': `var(--${TINT[m.family] ?? 'cyan'})`, animationDelay: `${Math.min(i, 14) * 45}ms` }">
        <component :is="m.id ? 'button' : 'div'" class="medal" :type="m.id ? 'button' : undefined" @click="m.id && go(`missions/${m.id}`)">
          <span class="hex"><Icon :name="m.icon" :size="26" /></span>
          <b>{{ m.title }}</b><span class="small faint">{{ day(m.date) }}</span>
        </component>
      </li>
    </ul>
  </HudPanel>
</template>

<style scoped>
.next { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 16px 22px; }
.next > div { display: flex; flex-direction: column; gap: 6px; }
.row { display: flex; gap: 8px; align-items: center; } .row svg { color: var(--c); } b { font-weight: 500; }
i { height: 6px; border-radius: 6px; background: rgba(126, 203, 255, 0.12); overflow: hidden; }
u { display: block; height: 100%; border-radius: inherit; background: var(--c); box-shadow: 0 0 12px var(--c); transition: width 1.3s cubic-bezier(0.2, 0.8, 0.2, 1); }
ul { list-style: none; margin: 4px -20px -18px; padding: 8px 20px 18px; display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x proximity; }
li { flex: 0 0 148px; scroll-snap-align: start; animation: rise 0.6s both; }
.medal { width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; text-align: center; gap: 5px; padding: 12px 6px; border: 0; background: none; border-radius: 14px; font-size: 14px; line-height: 1.25; }
button.medal:hover { background: rgba(126, 203, 255, 0.07); }
.hex { width: 74px; height: 80px; display: grid; place-items: center; color: var(--c); position: relative; margin-bottom: 4px; filter: drop-shadow(0 0 12px color-mix(in srgb, var(--c) 60%, transparent)); transition: transform 0.4s; }
.hex::before, .hex::after { content: ''; position: absolute; inset: 0; clip-path: polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%); }
.hex::before { background: linear-gradient(150deg, #fff, var(--c) 35%, color-mix(in srgb, var(--c) 35%, #000)); }
.hex::after { inset: 3px; background: radial-gradient(circle at 50% 30%, color-mix(in srgb, var(--c) 40%, #0a1626), #07111e 75%); }
.hex svg { position: relative; z-index: 1; }
.medal:hover .hex { transform: rotateY(180deg); } .medal:hover .hex svg { transform: rotateY(180deg); }
@media (max-width: 860px) { .next { grid-template-columns: minmax(0, 1fr); } }
</style>
