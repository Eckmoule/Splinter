<script setup>
// Fraîcheur des données et bouton de mise à jour (récupération Garmin et export Drive).
// Pendant une synchro, l'état est relu toutes les 3 s ; à la fin, les pages se rechargent.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { refreshAll, request, snapshot } from '../lib/api'
import { when } from '../lib/format'
import Icon from '../ui/Icon.vue'

const status = ref(null)
const error = ref('')
const lost = ref(false) // le serveur ne répond plus
let timer = null

async function refresh() {
  try {
    const wasRunning = status.value?.running
    const back = lost.value
    const before = status.value?.last_ok
    status.value = await request('sync')
    error.value = ''
    lost.value = false
    // fin d'une synchro, ou synchro faite par la tâche planifiée pendant que la page était ouverte
    if (back || (!status.value.running && status.value.ok && (wasRunning || (before && before !== status.value.last_ok)))) refreshAll()
  } catch (e) {
    error.value = e.message
    lost.value = !e.status
  }
  clearTimeout(timer)
  timer = setTimeout(refresh, status.value?.running ? 3000 : lost.value ? 10000 : 120000)
}
async function start() {
  error.value = ''
  try { await request('sync', { method: 'POST' }) } catch (e) { if (e.status !== 409) { error.value = e.message; lost.value = !e.status; return } }
  status.value = { ...status.value, running: true }
  clearTimeout(timer)
  timer = setTimeout(refresh, 3000)
}
onMounted(() => (snapshot ? request('sync').then((s) => (status.value = s)).catch(() => {}) : refresh()))
onBeforeUnmount(() => clearTimeout(timer))

const failed = computed(() => status.value && !status.value.running && status.value.ok === false)
const detail = computed(() => {
  const s = status.value
  if (!s) return ''
  return [s.last_ok && `Dernière synchro réussie ${when(s.last_ok)}`, s.last_run && `Dernière activité ${when(s.last_run)}`,
    failed.value && `Échec de la dernière tentative : ${s.message}`].filter(Boolean).join('\n')
})
</script>

<template>
  <div class="sync" :title="snapshot ? `Copie en lecture seule, mise à jour après chaque synchro du PC\n${detail}` : error || detail">
    <span class="state" aria-live="polite">
      <i :class="error || failed ? 'ko' : status?.running ? 'run' : 'ok'" />
      <span v-if="snapshot" class="txt keep">Copie {{ when(snapshot) }}</span>
      <span v-else class="txt">{{ lost ? 'Splinter ne répond plus' : status?.running ? 'Mise à jour…' : error || failed ? 'Échec de la mise à jour' : `Données ${when(status?.last_ok)}` }}</span>
    </span>
    <button v-if="!snapshot" type="button" class="btn round" :disabled="status?.running" aria-label="Mettre à jour les données" title="Mettre à jour" @click="start"><Icon name="refresh" :size="18" :class="{ turning: status?.running }" /></button>
  </div>
</template>

<style scoped>
.sync { display: flex; align-items: center; gap: 12px; font-size: 14px; color: var(--ink-2); }
.state { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; }
i { width: 8px; height: 8px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 10px var(--ok); }
i.run { background: var(--warn); box-shadow: 0 0 10px var(--warn); animation: pulse 1s infinite; }
i.ko { background: var(--bad); box-shadow: 0 0 10px var(--bad); }
.turning { animation: spin 1s linear infinite; }
@media (max-width: 860px) { .txt:not(.keep) { display: none; } .keep { font-size: 13px; } }
</style>
