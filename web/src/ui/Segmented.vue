<script setup>
// Choix exclusif sous forme de boutons. `options` : [{ id, label, icon? }]
import Icon from './Icon.vue'
defineProps({ options: Array, modelValue: [String, Number], label: String })
defineEmits(['update:modelValue'])
</script>

<template>
  <div class="seg" role="group" :aria-label="label">
    <button v-for="o in options" :key="o.id" type="button" :class="{ on: o.id === modelValue }" :aria-pressed="o.id === modelValue" @click="$emit('update:modelValue', o.id)">
      <Icon v-if="o.icon" :name="o.icon" :size="16" />{{ o.label }}
    </button>
  </div>
</template>

<style scoped>
.seg { display: inline-flex; padding: 3px; gap: 2px; border-radius: 999px; border: 1px solid var(--line); background: rgba(3, 8, 15, 0.66); max-width: 100%; overflow-x: auto; scrollbar-width: none; }
button { display: inline-flex; align-items: center; gap: 6px; border: 0; background: none; color: var(--ink-2); padding: 6px 13px; border-radius: 999px; font-size: 13px; white-space: nowrap; transition: color 0.2s, background 0.25s, box-shadow 0.25s; }
button:hover { color: var(--ink); }
button.on { color: #03131a; font-weight: 600; background: linear-gradient(95deg, var(--accent), var(--accent-2)); box-shadow: 0 0 18px -4px var(--accent); }
</style>
