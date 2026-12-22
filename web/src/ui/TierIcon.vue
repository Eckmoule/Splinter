<script setup>
// Insigne d'un palier de niveau : le personnage de la mythologie, dans sa couleur. `locked` : pas encore débloqué.
// Dessins au trait sur une grille de 32 ; les tracés commençant par « * » sont remplis d'un voile de couleur.
import { computed } from 'vue'

const props = defineProps({ tier: Object, size: { type: Number, default: 44 }, locked: Boolean })

const ICONS = {
  // le rocher poussé sur la pente
  sisyphe: [
    'M2 29 30 19',
    '*M25.7 16.7a5.5 5.5 0 1 1-11 0 5.5 5.5 0 0 1 11 0Z',
    'M14.4 11.5a1.9 1.9 0 1 1-3.8 0 1.9 1.9 0 0 1 3.8 0Z',
    'M11.6 14 7.5 19.5M11.6 14l3.3 1.6M11.2 15.2l3.6 2.4M7.5 19.5l2.2 3-.7 3.2M7.5 19.5 3.6 28.3',
    'M21.5 3.5v4M19.5 5.5l2-2 2 2',
  ],
  // les ailes de cire, le soleil, une plume qui se détache
  icare: [
    '*M15 14C11 9 6 8 2 9c2 1 3 2 3.5 3.5-1.5 0-3 .7-4 1.8 2 0 4 .4 5.5 1.3-1 .8-1.6 1.8-1.8 3 3-1.6 6-2.6 9.8-3.6Z',
    '*M17 14c4-5 9-6 13-5-2 1-3 2-3.5 3.5 1.5 0 3 .7 4 1.8-2 0-4 .4-5.5 1.3 1 .8 1.6 1.8 1.8 3-3-1.6-6-2.6-9.8-3.6Z',
    'M17.6 10.6a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 0 1 3.2 0Z',
    'M16 12.2V21M16 21l-2 5.5M16 21l2 5.5',
    'M18 3.5a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z',
    'M22 24.5c1.4-.9 2.9-.8 3.8.6-1.4.5-2.9.3-3.8-.6ZM22 24.5l3.8.6',
  ],
  // le coureur de fond couronné d'olivier
  ladas: [
    'M14 28.5C7 26.5 3.5 19.5 5 11',
    'M18 28.5c7-2 10.5-9 9-17.5',
    '*M5.1 13Q4.4 11.3 2.6 10.8Q3.3 12.5 5.1 13ZM5.4 18Q4.05 16.7 2.2 17Q3.55 18.3 5.4 18ZM7.6 23Q5.84 22.76 4.8 24.2Q6.56 24.44 7.6 23ZM11 26.3Q9.55 27.13 9.6 28.8Q11.05 27.97 11 26.3Z',
    '*M26.9 13Q27.6 11.3 29.4 10.8Q28.7 12.5 26.9 13ZM26.6 18Q27.95 16.7 29.8 17Q28.45 18.3 26.6 18ZM24.4 23Q26.16 22.76 27.2 24.2Q25.44 24.44 24.4 23ZM21 26.3Q22.45 27.13 22.4 28.8Q20.95 27.97 21 26.3Z',
    'M19.1 8.5a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 0 1 3.2 0Z',
    'M16.9 11 15 16.5M16.6 11.8l-2.4 1.3-1.6-1.5M16.8 11.8l2 1.6 2.1-.9M15 16.5l3 2.1-.5 3.6M15 16.5l-1.6 3.3-3 .4',
  ],
  // le messager et son message, lancé sur la route
  phidippides: [
    'M22 5.5a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z',
    'M18.6 9.5 16 16.5M18.4 10.5l3 1.5 2-1.6M18.2 10.5l-2.8.8-1.9 2.4M16 16.5l4 2.5-.6 5M16 16.5l-3 3.6-4 1.2',
    '*M23.6 7.4h3.6v3.8h-3.6Z',
    'M3 11h6M2 15h5M4 19h4M6 27.5h22',
  ],
  // le navire du long retour
  ulysse: [
    '*M4.5 19.5h23l-3.6 5.2H8.1Z',
    'M16 19.5V3.5M16 3.5l3.2 1.1L16 5.7',
    '*M16.8 6.5c3.8 2 6.3 5.6 6.8 11H16.8Z',
    'M15.2 8.5c-2.8 2-4.6 4.9-5 9h5',
    'M2 28.5c2-1.2 4-1.2 6 0s4 1.2 6 0 4-1.2 6 0 4 1.2 6 0 2.5-.8 4-.4',
  ],
  // la sandale ailée
  persee: [
    '*M4 23.5h18.5a4 4 0 0 0 4-4c0-.8-.6-1.4-1.4-1.5l-7.2-1-3.4-5.2H8a4 4 0 0 0-4 4Z',
    'M10.5 16.8l4.3-.8M11.5 20l5.2-1.3M4 26.5h22',
    '*M8.6 11.6C6.2 8.2 6.1 4.6 8 2c.6 1.8 1.6 3 3.2 3.8-1.3.5-2 1.5-2 2.8 1.3-.4 2.6-.3 3.8.4-1.2.5-2 1.4-2.3 2.6',
    'M5.6 12.2C3.6 10.4 2.8 8 3.2 5.6',
  ],
  // la pomme d'or
  atalante: [
    '*M16 9c-2.4-2-7.2-2.3-9.2 1.3-2.4 4.6.3 13.1 5 15.2 1.6.7 2.8 0 4.2 0s2.6.7 4.2 0c4.7-2.1 7.4-10.6 5-15.2C23.2 6.7 18.4 7 16 9Z',
    'M16 9c0-2.6 1-4.7 2.9-6.3',
    '*M18.6 5.5c1.8-1.8 4.7-2.1 6.5-1-1.6 1.7-4.2 2.2-6.5 1Z',
    'M10.3 12.6c-.9 1.3-1.2 3-1 4.6',
    'M27 15.5l.5 1.5 1.5.5-1.5.5-.5 1.5-.5-1.5-1.5-.5 1.5-.5Z',
  ],
  // le casque à crête
  achille: [
    'M8 9.5C9 5 12.2 2.5 16 2.5s7 2.5 8 7',
    'M16 2.5v6M12 3.6l1 4.6M20 3.6l-1 4.6',
    '*M7 28.5V17.5a9 9 0 0 1 18 0v11h-5.5v-7h-2L16 25.5l-1.5-4h-2v7Z',
    'M10 17.5h4.2M17.8 17.5H22',
  ],
  // le géant de bronze, gardien de l'île
  talos: [
    '*M12.5 2.5h7v5.5h-7Z',
    'M14.3 5.2h.8M16.9 5.2h.8M16 8v2',
    '*M10.5 10h11l-1 9h-9Z',
    'M10.5 10.5 7 18l1 3M21.5 10.5 25 18l-1 3M12.5 19l-.5 8.5M19.5 19l.5 8.5M13 13.5h6',
    'M3 29.5c2.2-1 4.4-1 6.5 0s4.4 1 6.5 0 4.4-1 6.5 0 4.4 1 6.5 0',
  ],
  // la massue et les douze travaux
  heracles: [
    '*M21 3.5c3 1.2 4.8 4.4 4.2 7.3L13 26.6a2.8 2.8 0 0 1-4.3-3.6L19.5 9c-.8-2.1-.5-4.2 1.5-5.5Z',
    'M20.6 9.6l2 1.5M23.5 6.4l1.4 1.2M18.5 13.3l1.7 1.3',
    'M4 6h.01M5.5 10h.01M4.5 14h.01M27.5 21h.01M24 25h.01M28 27.5h.01',
  ],
  // la syrinx, flûte des montagnes
  pan: [
    '*M6 5h2.6v22H6ZM9.4 5H12v19H9.4ZM12.8 5h2.6v16h-2.6ZM16.2 5h2.6v13h-2.6ZM19.6 5h2.6v10h-2.6ZM23 5h2.6v7H23Z',
    'M4.8 9.2h22',
  ],
  // l'arc et la lune
  artemis: [
    'M10.5 3c7.5 5 7.5 21 0 26M10.5 3v26',
    'M6.5 16H27M27 16l-3.2-2.2M27 16l-3.2 2.2M6.5 16l-2-2M6.5 16l-2 2M9 16l-2-2M9 16l-2 2',
    '*M26.5 2.8a4 4 0 1 0 2.8 6.8 3.2 3.2 0 1 1-2.8-6.8Z',
  ],
  // la lyre sous le soleil
  apollon: [
    'M12 26.5C9.5 22 9 16 10 12c.8-3.5-.5-6.5-3.5-8M20 26.5c2.5-4.5 3-10.5 2-14.5-.8-3.5.5-6.5 3.5-8',
    '*M11 26.5h10l-1 2.5h-8Z',
    'M9.8 10.5h12.4M13.5 10.5v16M16 10.5v16M18.5 10.5v16',
    'M16 2v3M12.5 3.2l1 1.4M19.5 3.2l-1 1.4',
  ],
  // le caducée ailé
  hermes: [
    'M16 4.8V30',
    'M17.5 3.3a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z',
    '*M15 6.5C12 4.5 8 4.5 5 6c1.5.5 2.5 1.3 3 2.4-1.2 0-2.3.5-3 1.3 2.5-.2 5 0 10-.6ZM17 6.5c3-2 7-2 10-.5-1.5.5-2.5 1.3-3 2.4 1.2 0 2.3.5 3 1.3-2.5-.2-5 0-10-.6Z',
    'M13 12c0 2.5 6 2.5 6 5s-6 2.5-6 5 6 2.5 6 5M19 12c0 2.5-6 2.5-6 5s6 2.5 6 5-6 2.5-6 5',
    'M13 12c-.5-1.2.2-2.2 1.3-2.2M19 12c.5-1.2-.2-2.2-1.3-2.2',
  ],
  // la foudre sous le nuage
  zeus: [
    'M8 12.5h16a3.5 3.5 0 0 0 0-7 5 5 0 0 0-9.5-1.5A4 4 0 0 0 8 6.5a3 3 0 0 0 0 6Z',
    '*M18 12.5l-5.5 8h5L14.5 30l8.5-12.5h-5l2.5-5Z',
    'M7 21l-2.5 1.2M26.5 21l2.5 1.2M8.5 26l-1.8 1.8',
  ],
  // la torche du feu volé
  promethee: [
    '*M17 2c1 3 5 5 5 8.5a5 5 0 0 1-10 0c0-2 1-3.2 2.2-4.2.3 1.5 1 2.5 2 2.8C15.5 6.5 16 4 17 2Z',
    'M12.5 15.5h9l-1 2.2h-7Z',
    '*M13.8 17.7h6.4L18.8 30h-3.6Z',
    'M24.5 6l1.2-1.2M26 10.5h1.6M8.5 7.5 7.3 6.3',
  ],
  // le soleil qui se lève sur l'horizon
  hyperion: [
    '*M8 23.5a8 8 0 0 1 16 0Z',
    'M2 23.5h28M6 27.5h20M11 30.5h10',
    'M16 6v4M7.5 9.3l2.4 2.9M24.5 9.3l-2.4 2.9M3.3 16.5l3.4 1.3M28.7 16.5l-3.4 1.3',
  ],
  // la grande vague du fleuve qui encercle le monde
  ocean: [
    '*M3 23c4 .5 6.5-1.5 7.5-5 1.3-4.5 5-7.5 10-7.5 4.5 0 8 3 8.5 7-2.2-1.6-5.3-1.4-6.8.8 2.2.4 3.5 2.4 2.8 4.7Z',
    'M2 28c2-1.2 4-1.2 6 0s4 1.2 6 0 4-1.2 6 0 4 1.2 6 0 2.5-.8 4-.4',
    'M6 7.5a11 11 0 0 1 20 0M26 7.5l.4-2.6M26 7.5l-2.6-.4',
  ],
  // le ciel porté sur les épaules
  atlas: [
    '*M23 9.5a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z',
    'M9 9.5h14M16 2.5c-2.4 3.8-2.4 10.2 0 14M16 2.5c2.4 3.8 2.4 10.2 0 14',
    'M17.5 19.3a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z',
    'M12.5 21.5h7M12.5 21.5 10 15.5M19.5 21.5l2.5-6M16 21.5V26M16 26l-3.5 4M16 26l3.5 4',
  ],
  // la faucille et le sablier
  cronos: [
    '*M7 9.5C12 3.5 23 4 26 12.5c-4-4-10-5-15.5-1.5Z',
    'M9.2 9.8 6.5 29M7.2 21.5l2 .3M6.8 25l2 .3',
    'M19.5 19h7M19.5 29.5h7M20.5 19c0 3 4.5 3.5 4.5 5.2s-4.5 2.2-4.5 5.3M25.5 19c0 3-4.5 3.5-4.5 5.2s4.5 2.2 4.5 5.3',
  ],
  // le sommet sous la voûte étoilée
  ouranos: [
    '*M3 28.5l9-13 4 5 5-8.5 8 16.5Z',
    'M21 12V4.5l4 1.6-4 1.6',
    'M10.3 18l1.7 1.2 1.6-1.6M19.3 15.2l1.7 1.6 1.6-1.1',
    'M7 4.5l.7 1.6 1.6.7-1.6.7L7 9.1l-.7-1.6-1.6-.7 1.6-.7Z',
    'M13 3h.01M28.5 11h.01M4.5 13h.01M16 9h.01',
  ],
}

const parts = computed(() => (ICONS[props.tier.key] ?? []).map((d) => (d.startsWith('*') ? { d: d.slice(1), fill: true } : { d, fill: false })))
</script>

<template>
  <span class="tier" :class="{ locked }" :style="{ '--c': tier.color, width: `${size}px`, height: `${size}px` }" role="img" :aria-label="locked ? `${tier.name}, palier à débloquer` : tier.name">
    <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path v-for="(p, i) in parts" :key="i" :d="p.d" :fill="p.fill ? 'currentColor' : 'none'" :fill-opacity="p.fill ? 0.22 : null" />
    </svg>
  </span>
</template>

<style scoped>
.tier {
  flex: none; display: inline-grid; place-items: center; border-radius: 50%; color: var(--c);
  background: radial-gradient(circle at 50% 35%, color-mix(in srgb, var(--c) 30%, #07111d), #060d17 72%);
  border: 1.5px solid color-mix(in srgb, var(--c) 75%, transparent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--c) 10%, transparent), 0 0 22px -6px var(--c);
}
svg { width: 66%; height: 66%; filter: drop-shadow(0 0 4px color-mix(in srgb, var(--c) 70%, transparent)); }
.locked { color: var(--ink-3); border-color: var(--line-2); background: #070e18; box-shadow: none; opacity: 0.45; }
.locked svg { filter: none; }
</style>
