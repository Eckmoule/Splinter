<script setup>
// Nom d'une course mise en avant.
import { ref } from 'vue'
import { refreshAll, request } from '../lib/api'
import { day, num } from '../lib/format'
import Modal from '../ui/Modal.vue'

const props = defineProps({ run: Object })
const emit = defineEmits(['close'])
const name = ref(props.run.name)
const error = ref('')
async function save() {
  try {
    await request(`courses/${props.run.id}`, { method: 'PUT', body: { starred: true, name: name.value } })
    refreshAll()
    emit('close')
  } catch (e) { error.value = e.message }
}
</script>

<template>
  <Modal :title="run.race ? 'Renommer la course' : 'Mettre en avant cette sortie'" @close="$emit('close')">
    <form @submit.prevent="save">
      <p class="muted">{{ day(run.date) }} · {{ num(run.km, 1) }} km · {{ num(run.d_plus) }} m D+</p>
      <label class="field">Nom de la course<input v-model.trim="name" required maxlength="80" /></label>
      <p v-if="error" class="down small">{{ error }}</p>
      <button type="submit" class="btn primary">Enregistrer</button>
    </form>
  </Modal>
</template>

<style scoped>form { display: flex; flex-direction: column; gap: 14px; } .btn { align-self: flex-end; }</style>
