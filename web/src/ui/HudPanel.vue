<script setup>
// Panneau « HUD » : titre, zone d'actions, halo qui suit le curseur, apparition décalée (`delay`).
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { onceVisible } from '../lib/motion'

defineProps({ title: String, subtitle: String, delay: { type: Number, default: 0 }, live: Boolean, flush: Boolean, domain: String })
const el = ref(null)
const shown = ref(false)
let stop = null
onMounted(() => { stop = onceVisible(el.value, () => (shown.value = true), 0.05) })
onBeforeUnmount(() => stop?.())

function spotlight(e) {
  const node = el.value // nul pendant l'animation de sortie de page : le panneau reçoit encore le curseur
  if (!node) return
  const r = node.getBoundingClientRect()
  node.style.setProperty('--mx', `${e.clientX - r.left}px`)
  node.style.setProperty('--my', `${e.clientY - r.top}px`)
}
</script>

<template>
  <section ref="el" class="hud" :class="{ live, flush, shown }" :style="{ '--delay': `${delay}ms`, ...(domain ? { '--accent': `var(--${domain})` } : {}) }" @pointermove="spotlight">
    <header v-if="title || $slots.actions">
      <div>
        <h3 v-if="title" class="eyebrow">{{ title }}</h3>
        <p v-if="subtitle" class="small faint">{{ subtitle }}</p>
      </div>
      <div class="actions"><slot name="actions" /></div>
    </header>
    <slot />
  </section>
</template>

<style scoped>
.hud {
  position: relative; min-width: 0; padding: 18px 20px; border-radius: var(--radius); border: 1px solid var(--line);
  background: linear-gradient(165deg, var(--panel-top), var(--panel) 42%); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05), 0 26px 60px -34px #000;
  display: flex; flex-direction: column; gap: 14px; opacity: 0;
}
.hud.shown { animation: rise 0.7s cubic-bezier(0.2, 0.8, 0.2, 1) var(--delay) both; }
:root.still .hud { opacity: 1; }
.hud.flush { padding: 0; overflow: hidden; }
/* halo sous le curseur */
.hud::before {
  content: ''; position: absolute; inset: 0; border-radius: inherit; pointer-events: none; opacity: 0; transition: opacity 0.35s;
  background: radial-gradient(360px circle at var(--mx, 50%) var(--my, 0), color-mix(in srgb, var(--accent) 15%, transparent), transparent 65%);
}
.hud:hover::before { opacity: 1; }
/* filet lumineux ; il tourne sur les panneaux `live` */
.hud::after {
  content: ''; position: absolute; inset: -1px; border-radius: inherit; padding: 1px; pointer-events: none; opacity: 0.75;
  background: conic-gradient(from var(--sweep, 300deg), transparent 0 72%, var(--accent) 86%, var(--accent-2) 92%, transparent 100%);
  mask: linear-gradient(#000 0 0) content-box exclude, linear-gradient(#000 0 0);
}
.hud.live::after { animation: sweep 9s linear infinite; }
header { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
header .small { margin-top: 3px; }
.actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.hud.flush > header { position: absolute; z-index: 3; left: 20px; right: 20px; top: 18px; pointer-events: none; }
.hud.flush > header > * { pointer-events: auto; }
@media (max-width: 560px) { /* téléphone : les réglages passent sous le titre quand ils n'y tiennent pas */
  header { flex-wrap: wrap; } header > div:first-child { flex: 1 1 200px; } .actions { justify-content: flex-start; }
  .hud.flush > header { position: static; padding: 16px 18px 0; }
}
</style>
