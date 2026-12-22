<script setup>
// Bulle d'explication au survol, au focus clavier ou au toucher ; elle reste dans l'écran.
// Le créneau `trigger` remplace le bouton « i » par un élément au choix (rendu focalisable).
import { nextTick, ref } from 'vue'
import Icon from './Icon.vue'
defineProps({ label: { type: String, default: 'Explication' } })
const id = `tip-${Math.random().toString(36).slice(2, 8)}`
const root = ref(null)
const bubble = ref(null)
const open = ref(false)
const pos = ref({})
async function show() {
  open.value = true
  await nextTick()
  if (!open.value || !root.value || !bubble.value) return // refermée (ou démontée) avant d'avoir été placée
  const r = root.value.getBoundingClientRect()
  const b = bubble.value.getBoundingClientRect()
  const left = Math.max(12, Math.min(innerWidth - b.width - 12, r.left + r.width / 2 - b.width / 2))
  const below = r.bottom + b.height + 16 < innerHeight
  pos.value = { left: `${left}px`, top: `${below ? r.bottom + 8 : r.top - b.height - 8}px`, opacity: 1 }
}
const hide = () => { open.value = false; pos.value = {} }
</script>

<template>
  <span ref="root" class="tip" @mouseenter="show" @mouseleave="hide" @focusin="show" @focusout="hide">
    <span v-if="$slots.trigger" class="trigger" tabindex="0" :aria-label="label" :aria-describedby="open ? id : undefined"><slot name="trigger" /></span>
    <button v-else type="button" :aria-label="label" :aria-describedby="open ? id : undefined"><Icon name="info" :size="18" /></button>
    <Teleport to="body"><span v-if="open" :id="id" ref="bubble" class="bubble" role="tooltip" :style="pos"><slot /></span></Teleport>
  </span>
</template>

<style scoped>
.tip { display: inline-flex; }
button { border: 0; background: none; padding: 4px; color: var(--ink-3); display: inline-flex; border-radius: 50%; cursor: help; }
button:hover { color: var(--accent); }
.trigger { display: inline-flex; cursor: help; border-radius: 10px; outline-offset: 3px; }
.bubble {
  position: fixed; z-index: 90; max-width: min(380px, calc(100vw - 24px)); padding: 12px 14px; border-radius: 12px; opacity: 0; transition: opacity 0.15s;
  background: rgba(9, 18, 31, 0.97); border: 1px solid var(--line-2); box-shadow: 0 18px 50px -12px #000; color: var(--ink-2); font-size: 14px; line-height: 1.5; pointer-events: none;
}
</style>
