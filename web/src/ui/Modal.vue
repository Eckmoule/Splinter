<script setup>
// Fenêtre modale : Échap ou clic à l'extérieur pour fermer, focus gardé à l'intérieur.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import Icon from './Icon.vue'
defineProps({ title: String, wide: Boolean })
const emit = defineEmits(['close'])
const box = ref(null)
const before = document.activeElement
function onKey(e) {
  if (e.key === 'Escape') emit('close')
  if (e.key !== 'Tab') return
  const items = [...box.value.querySelectorAll('button, input, select, a[href]')].filter((x) => !x.disabled)
  const [first, last] = [items[0], items.at(-1)]
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
}
onMounted(() => { document.addEventListener('keydown', onKey); box.value.querySelector('input, button:not(.close)')?.focus() })
onBeforeUnmount(() => { document.removeEventListener('keydown', onKey); before?.focus?.() })
</script>

<template>
  <Teleport to="body">
    <div class="veil" @pointerdown.self="emit('close')">
      <div ref="box" class="modal" :class="{ wide }" role="dialog" aria-modal="true" :aria-label="title">
        <header><h2>{{ title }}</h2><button type="button" class="btn ghost round close" aria-label="Fermer" @click="emit('close')"><Icon name="close" /></button></header>
        <slot />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.veil { position: fixed; inset: 0; z-index: 80; display: grid; place-items: center; padding: 16px; background: rgba(2, 5, 10, 0.72); backdrop-filter: blur(6px); animation: fade 0.2s; overflow-y: auto; }
@keyframes fade { from { opacity: 0; } }
.modal.wide { width: min(1100px, 100%); max-height: calc(100vh - 40px); overflow-y: auto; }
.modal { width: min(560px, 100%); padding: 22px 24px 24px; border-radius: 22px; border: 1px solid var(--line-2); background: linear-gradient(165deg, #12243a, #091322 55%); box-shadow: 0 40px 120px -20px #000, 0 0 80px -40px var(--accent); display: flex; flex-direction: column; gap: 16px; animation: rise 0.35s both; }
header { display: flex; justify-content: space-between; align-items: center; }
h2 { font-size: 20px; font-weight: 500; }
</style>
