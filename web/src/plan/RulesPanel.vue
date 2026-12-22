<script setup>
// Repères du plan : allures et sensations, puis chaque groupe de règles.
import HudPanel from '../ui/HudPanel.vue'

defineProps({ paces: Array, note: String, rules: Array })
</script>

<template>
  <HudPanel v-if="paces.length" title="Allures et efforts" class="span-6 rules">
    <table>
      <thead><tr><th>Nom</th><th>Allure</th><th>Sensation</th></tr></thead>
      <tbody><tr v-for="x in paces" :key="x.name"><th scope="row">{{ x.name }}</th><td class="num">{{ x.pace }}</td><td class="muted">{{ x.feel }}</td></tr></tbody>
    </table>
    <p v-if="note" class="small faint">{{ note }}</p>
  </HudPanel>
  <HudPanel v-for="(r, i) in rules" :key="r.title" :title="r.title" :delay="40 * (i + 1)" class="span-6 rules">
    <ul><li v-for="item in r.items" :key="item">{{ item }}</li></ul>
  </HudPanel>
</template>

<style scoped>
.rules { gap: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
thead th { font-size: 12px; font-weight: 500; color: var(--ink-3); text-transform: uppercase; letter-spacing: 0.1em; }
tbody th { font-weight: 500; white-space: nowrap; }
ul { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 7px; color: var(--ink-2); }
li::marker { color: var(--accent); }
@media (max-width: 520px) { table { font-size: 13px; } th, td { padding: 6px 4px; } tbody th { white-space: normal; } }
</style>
