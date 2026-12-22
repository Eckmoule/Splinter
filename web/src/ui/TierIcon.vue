<script setup>
// Insigne d'un palier de niveau : le personnage de la mythologie, dans sa couleur. `locked` : pas encore débloqué.
defineProps({ tier: Object, size: { type: Number, default: 44 }, locked: Boolean })

const PATHS = {
  sisyphe: 'M2 20.5 22 8.5M13.9 11.1a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM2.5 9.5h2.5M2 12.5h2',
  icare: 'M11 12C9 7 5.5 5 2 5.5c1.3.8 2.2 1.7 2.7 2.8-1.2.1-2.2.6-3 1.4 1.6-.1 3 .2 4.2.9-.8.6-1.3 1.4-1.5 2.3 1.9-.7 3.9-1 6.6-.9ZM13 12c2-5 5.5-7 9-6.5-1.3.8-2.2 1.7-2.7 2.8 1.2.1 2.2.6 3 1.4-1.6-.1-3 .2-4.2.9.8.6 1.3 1.4 1.5 2.3-1.9-.7-3.9-1-6.6-.9ZM13.3 8.6a1.3 1.3 0 1 1-2.6 0 1.3 1.3 0 0 1 2.6 0ZM12 11v6.5l-1.5 3M12 17.5l1.5 3',
  phidippides: 'M17.2 4.2a1.7 1.7 0 1 1-3.4 0 1.7 1.7 0 0 1 3.4 0ZM14.5 7.5 12 13M9 9.8l3.6-1.8 3 2.6M12 13l-3.2 3.1H5.5M12 13l3.4 3.2-1.3 4.8',
  ulysse: 'M3 15.5h18l-2.8 4.5H5.8ZM12 15.5V3M12 4.5c3 1.5 5 4.5 5.5 8.5H12M12 3l2.5 1-2.5 1M2 22c1.5-.8 3-.8 4.5 0s3 .8 4.5 0 3-.8 4.5 0 3 .8 4.5 0',
  persee: 'M3.5 18.5h14a3 3 0 0 0 3-3c0-.6-.5-1-1.1-1.1L14 13.5l-2.7-4H6.5c-1.6 0-3 1.4-3 3ZM8 12.5l3-.5M8.5 15.5l4-1M6.5 9.5C5 7 5 4.5 6.5 2.5c.4 1.4 1.2 2.4 2.5 3-1 .4-1.5 1.2-1.5 2.2 1-.3 2-.2 3 .3-.9.4-1.5 1-1.8 1.8',
  atalante: 'M12 7.5c-1.8-1.6-5.5-1.8-7 1-1.8 3.5.2 10 3.8 11.6 1.2.5 2.1 0 3.2 0s2 .5 3.2 0c3.6-1.6 5.6-8.1 3.8-11.6-1.5-2.8-5.2-2.6-7-1ZM12 7.5c0-2 .8-3.6 2.2-4.8M14 4.5c1.4-1.4 3.6-1.6 5-.8-1.2 1.3-3.2 1.7-5 .8Z',
  achille: 'M5.5 8C6.5 4.5 9 2.5 12 2.5s5.5 2 6.5 5.5M12 2.5V6M5.5 21v-8.5a6.5 6.5 0 0 1 13 0V21H14v-5.5h-1.5L12 19l-.5-3.5H10V21Z',
  talos: 'M9.5 2.5h5v4h-5ZM6.5 8h11l1.5 7h-3.5l-.8 6.5H9.3L8.5 15H5ZM9 11h6M11 4.5h2',
  heracles: 'M15.8 3.2c2.3 1 3.7 3.4 3.2 5.6L9.6 20.6a2.1 2.1 0 0 1-3.2-2.7l8.2-10.6c-.6-1.6-.4-3.2 1.2-4.1ZM15.4 7.6l1.5 1.1M17.7 5.2l1 .9M14 10.3l1.3 1',
  hermes: 'M6 16a6 6 0 0 1 12 0ZM3.5 16h17M6.5 12.5C4.5 11 3 8.5 3 5.5c1.3 1.2 2.6 1.8 4 2-1 .7-1.4 1.6-1.4 2.6 1-.4 2-.4 3 0M17.5 12.5c2-1.5 3.5-4 3.5-7-1.3 1.2-2.6 1.8-4 2 1 .7 1.4 1.6 1.4 2.6-1-.4-2-.4-3 0',
  zeus: 'M14 2 5.5 13.2h5.8L9.5 22l9-12h-6ZM19 3.5l1.5-1M20.5 7h2M4 18l-1.5 1',
  atlas: 'M17 8a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM7 8h10M12 3c-1.7 2.8-1.7 7.2 0 10M12 3c1.7 2.8 1.7 7.2 0 10M4 21.5c0-3.8 2.6-6.3 5.5-7.2M20 21.5c0-3.8-2.6-6.3-5.5-7.2',
  chronos: 'M6 2.5h12M6 21.5h12M7.5 2.5c0 5 9 6 9 9.5s-9 4.5-9 9.5M16.5 2.5c0 5-9 6-9 9.5s9 4.5 9 9.5M9.5 19.5h5M10.5 8h3',
}
</script>

<template>
  <span class="tier" :class="{ locked }" :style="{ '--c': tier.color, width: `${size}px`, height: `${size}px` }" role="img" :aria-label="locked ? `${tier.name}, palier à débloquer` : tier.name">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="PATHS[tier.key]" /></svg>
  </span>
</template>

<style scoped>
.tier {
  flex: none; display: inline-grid; place-items: center; border-radius: 50%; color: var(--c);
  background: radial-gradient(circle at 50% 35%, color-mix(in srgb, var(--c) 30%, #07111d), #060d17 72%);
  border: 1.5px solid color-mix(in srgb, var(--c) 75%, transparent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--c) 10%, transparent), 0 0 22px -6px var(--c);
}
svg { width: 62%; height: 62%; filter: drop-shadow(0 0 4px color-mix(in srgb, var(--c) 70%, transparent)); }
.locked { color: var(--ink-3); border-color: var(--line-2); background: #070e18; box-shadow: none; opacity: 0.45; }
.locked svg { filter: none; }
</style>
