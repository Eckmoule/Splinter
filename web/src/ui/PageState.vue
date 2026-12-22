<script setup>
// Attente ou erreur de chargement d'une page.
defineProps({ error: String })
</script>

<template>
  <div class="state" role="status">
    <p v-if="error" class="down">{{ error }}</p>
    <template v-else><i /><p class="muted">Lecture de tes données…</p></template>
  </div>
</template>

<style scoped>
.state { min-height: 60vh; display: grid; place-content: center; justify-items: center; gap: 18px; text-align: center; }
i { width: 54px; height: 54px; border-radius: 50%; border: 2px solid var(--line); border-top-color: var(--accent); box-shadow: 0 0 24px -6px var(--accent); animation: spin 0.9s linear infinite; }
</style>
