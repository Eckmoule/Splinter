<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { dataVersion, load } from '../lib/api'
import { num } from '../lib/format'
import { PAGES, current } from '../lib/router'
import Icon from '../ui/Icon.vue'
import TierIcon from '../ui/TierIcon.vue'

// le logo prend l'insigne du palier du jour et mène aux paliers (Odyssée) ; le bandeau de ninja tant qu'il n'est pas connu.
// Un point orange sur Santé quand la sentinelle donne une alerte sérieuse.
const tiers = ref(null)
const alert = ref(false)
const read = async () => {
  try {
    const cockpit = await load('cockpit')
    tiers.value = cockpit.tiers
    alert.value = !!cockpit.alert
  } catch { tiers.value = null; alert.value = false }
}
onMounted(read)
watch(dataVersion, read)
const tier = computed(() => tiers.value?.all[tiers.value.today] ?? null)
const next = computed(() => tiers.value?.climb && tiers.value.all[tiers.value.climb.index])
const earned = computed(() => tiers.value && tiers.value.all[tiers.value.earned])
const label = computed(() => (tier.value
  ? `Palier du jour : ${tier.value.name} (niveau ${num(tiers.value.level, 1)})${next.value ? ` · ${next.value.name} à ${next.value.level}` : ''} · record : ${earned.value.name} (${num(tiers.value.record.level, 1)})`
  : 'Splinter, accueil'))
</script>

<template>
  <nav class="rail" aria-label="Pages">
    <a class="logo" :href="tier ? '#/odyssee' : '#/'" :aria-label="label" :title="tier ? label : undefined">
      <TierIcon v-if="tier" :tier="tier" :size="46" />
      <!-- bandeau de ninja aux quatre couleurs des domaines ; mêmes tracés que public/favicon.svg -->
      <svg v-else viewBox="0 2 64 32" aria-hidden="true">
        <defs><linearGradient id="band" gradientUnits="userSpaceOnUse" x1="2" x2="62"><stop offset="0" stop-color="#4c9dff" /><stop offset=".36" stop-color="#a488ff" /><stop offset=".68" stop-color="#ff6aa2" /><stop offset="1" stop-color="#ffa04a" /></linearGradient></defs>
        <path d="M2 11.5C12 5.5 36 5.5 46 11.5L46 25C36 31 12 31 2 25C0.5 20.5 0.5 16 2 11.5ZM45 13.5C47.5 11.5 50.5 12.5 51 15.5L51 21C50.5 24 47.5 25 45 23ZM49.5 17C52 10 57 12.5 62.5 5C63.5 12 59 19.5 50 19.5ZM49.5 18.5C54 18.5 55.5 26.5 62 27.5C58 32.5 51.5 29.5 48.5 20.5Z" fill="url(#band)" />
        <path d="M8.5 15.2C13.5 14.5 18.5 16.5 21.3 21C16 23 10 21.3 8.5 15.2ZM39.5 15.2C34.5 14.5 29.5 16.5 26.7 21C32 23 38 21.3 39.5 15.2Z" fill="#eafcff" />
      </svg>
      <span class="name">Splinter</span>
    </a>
    <ul>
      <li v-for="p in PAGES" :key="p.name">
        <a :href="`#/${p.path}`" :class="{ on: p.name === current.name }" :aria-current="p.name === current.name ? 'page' : undefined" :style="{ '--a': p.accent, '--b': p.accent2 }">
          <Icon :name="p.icon" :size="23" /><span>{{ p.label }}</span>
          <i v-if="alert && p.name === 'sante'" class="dot" role="img" aria-label="Alerte de la sentinelle" title="Alerte de la sentinelle" />
        </a>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.rail { position: sticky; top: 0; height: 100vh; padding: 24px 16px 18px; display: flex; flex-direction: column; gap: 26px; border-right: 1px solid var(--line); background: linear-gradient(180deg, rgba(6, 13, 24, 0.72), rgba(3, 7, 13, 0.4)); z-index: 20; }
.logo { display: flex; align-items: center; gap: 12px; padding: 0 8px; text-decoration: none; font-size: 22px; font-weight: 500; font-stretch: 120%; letter-spacing: 0.02em; }
.logo > svg { width: 48px; flex: none; filter: drop-shadow(0 0 12px rgba(164, 136, 255, 0.55)); }
ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; flex: 1; }
li a { position: relative; display: flex; align-items: center; gap: 14px; padding: 12px 14px; border-radius: 13px; text-decoration: none; color: var(--ink-2); font-size: 16px; border: 1px solid transparent; transition: color 0.2s, background 0.25s; }
li a:hover { color: var(--ink); background: rgba(126, 203, 255, 0.06); }
li a svg { flex: none; transition: filter 0.3s, color 0.3s; }
.dot { width: 10px; height: 10px; margin-left: auto; border-radius: 50%; background: var(--orange); box-shadow: 0 0 0 3px rgba(5, 11, 20, 0.9), 0 0 14px var(--orange); }
li a.on { color: var(--ink); border-color: color-mix(in srgb, var(--a) 45%, transparent); background: linear-gradient(95deg, color-mix(in srgb, var(--a) 26%, transparent), transparent 90%); box-shadow: inset 0 0 22px -10px var(--a); }
li a.on svg { color: var(--a); filter: drop-shadow(0 0 8px var(--a)); }
li a.on::before { content: ''; position: absolute; left: -17px; top: 22%; bottom: 22%; width: 3px; border-radius: 3px; background: linear-gradient(var(--a), var(--b)); box-shadow: 0 0 14px var(--a); }
@media (max-width: 1500px) {
  .rail { padding: 18px 10px; align-items: center; }
  .logo .name { display: none; } .logo { padding: 0; }
  li a { flex-direction: column; gap: 5px; padding: 11px 4px; font-size: 11.5px; width: 74px; text-align: center; }
  li a.on::before { left: -11px; }
  .dot { position: absolute; top: 9px; left: calc(50% + 9px); margin: 0; }
}
@media (max-width: 860px) {
  .rail { position: fixed; inset: auto 0 0 0; height: auto; padding: 6px 6px calc(6px + env(safe-area-inset-bottom)); border: 0; border-top: 1px solid var(--line-2); background: rgba(5, 11, 20, 0.94); backdrop-filter: blur(14px); }
  .logo { display: none; }
  ul { flex-direction: row; justify-content: space-between; width: 100%; gap: 0; }
  li { flex: 1; } li a { width: auto; padding: 7px 0 5px; font-size: 10.5px; gap: 3px; }
  .dot { top: 5px; }
  li a.on::before { left: 26%; right: 26%; top: -7px; bottom: auto; width: auto; height: 3px; }
}
</style>
