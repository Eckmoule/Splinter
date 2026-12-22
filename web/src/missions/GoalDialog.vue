<script setup>
// Ajout, modification ou suppression d'un objectif.
import { onMounted, reactive, ref } from 'vue'
import { load, refreshAll, request } from '../lib/api'
import { day, num } from '../lib/format'
import Icon from '../ui/Icon.vue'
import Modal from '../ui/Modal.vue'

const props = defineProps({ goal: Object })
const emit = defineEmits(['close'])
const g = props.goal
const form = reactive({
  id: g?.id, name: g?.name ?? '', date: g?.date ?? '', distance_km: g?.distance_km ?? null, d_plus_m: g?.d_plus_m ?? null, main: !!g?.main, reference: g?.reference ?? null,
})
const runs = ref([])
const error = ref('')
const busy = ref(false)
const confirming = ref(false)

onMounted(async () => {
  try { runs.value = (await load('missions')).runs.filter((r) => r.race || r.km >= 12 || r.id === form.reference) } catch { /* la liste des références reste vide */ }
})
async function act(fn) {
  busy.value = true
  error.value = ''
  try {
    await fn()
    refreshAll()
    emit('close')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
const save = () => act(() => request('objectifs', { method: 'PUT', body: { ...form, d_plus_m: form.d_plus_m || null, reference: form.reference || null } }))
const remove = () => {
  if (!confirming.value) { confirming.value = true; return }
  act(() => request(`objectifs/${form.id}`, { method: 'DELETE' }))
}
</script>

<template>
  <Modal :title="goal ? 'Modifier l\'objectif' : 'Nouvel objectif'" @close="$emit('close')">
    <form @submit.prevent="save">
      <label class="field wide">Nom<input v-model.trim="form.name" required maxlength="80" placeholder="Nom de la course" /></label>
      <label class="field">Date<input v-model="form.date" type="date" required /></label>
      <label class="field">Distance (km)<input v-model.number="form.distance_km" type="number" min="1" max="500" step="0.1" required /></label>
      <label class="field">Dénivelé positif (m)<input v-model.number="form.d_plus_m" type="number" min="0" max="30000" step="10" placeholder="facultatif" /></label>
      <label class="field wide">Sortie de référence, à battre
        <select v-model="form.reference">
          <option :value="null">Aucune</option>
          <option v-for="r in runs" :key="r.id" :value="r.id">{{ r.name }} · {{ day(r.date) }} · {{ num(r.km, 1) }} km, {{ num(r.d_plus) }} m D+</option>
        </select>
      </label>
      <label class="check wide"><input v-model="form.main" type="checkbox" /> Objectif principal</label>
      <p v-if="error" class="down small wide">{{ error }}</p>
      <div class="foot wide">
        <button v-if="goal" type="button" class="btn ghost" :class="{ sure: confirming }" :disabled="busy" @click="remove"><Icon name="trash" :size="17" />{{ confirming ? 'Confirmer la suppression' : 'Supprimer' }}</button>
        <button type="submit" class="btn primary" :disabled="busy">Enregistrer</button>
      </div>
    </form>
  </Modal>
</template>

<style scoped>
form { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.wide { grid-column: 1 / -1; }
.field input, .field select { width: 100%; min-width: 0; }
.check { display: flex; gap: 10px; align-items: center; }
.check input { width: 18px; height: 18px; accent-color: var(--accent); }
.foot { display: flex; justify-content: flex-end; gap: 10px; flex-wrap: wrap; }
.sure { color: var(--bad); border-color: var(--bad); }
select option { background: #0b1626; }
@media (max-width: 560px) { form { grid-template-columns: minmax(0, 1fr); } }
</style>
