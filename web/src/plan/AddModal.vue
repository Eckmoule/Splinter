<script setup>
// Ajouter une séance qui n'était pas prévue et que la montre n'a pas enregistrée.
import { computed, ref } from 'vue'
import { addDays } from '../lib/format'
import Modal from '../ui/Modal.vue'
import { TYPE_NAMES, shortDay } from './meta'

const props = defineProps({ week: Object, today: String, busy: Boolean })
const emit = defineEmits(['close', 'save'])
const days = computed(() => Array.from({ length: 7 }, (_, i) => addDays(props.week.start, i)).filter((d) => d <= props.today))
const day = ref(days.value.includes(props.today) ? props.today : days.value.at(-1))
const type = ref('renfo')
const minutes = ref(25)
const title = ref('')
const ok = computed(() => day.value && minutes.value >= 1 && minutes.value <= 600)
</script>

<template>
  <Modal :title="`Ajouter une séance · semaine ${week.n}`" @close="emit('close')">
    <p class="small faint">Pour une séance faite sans montre. Une sortie enregistrée par Garmin apparaît toute seule dans sa semaine.</p>
    <div class="grid">
      <label class="field">Jour
        <select v-model="day"><option v-for="d in days" :key="d" :value="d">{{ shortDay(d) }}</option></select>
      </label>
      <label class="field">Type
        <select v-model="type"><option v-for="(name, id) in TYPE_NAMES" :key="id" :value="id">{{ name }}</option></select>
      </label>
      <label class="field">Durée (min)
        <input v-model.number="minutes" type="number" min="1" max="600" inputmode="numeric">
      </label>
      <label class="field wide">Nom (facultatif)
        <input v-model="title" type="text" maxlength="80" placeholder="Par exemple : renfo sans montre">
      </label>
    </div>
    <div class="actions">
      <button type="button" class="btn ghost" @click="emit('close')">Annuler</button>
      <button type="button" class="btn primary" :disabled="busy || !ok" @click="emit('save', { date: day, type, minutes, title: title || null })">Ajouter</button>
    </div>
  </Modal>
</template>

<style scoped>
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.wide { grid-column: 1 / -1; }
.actions { display: flex; justify-content: flex-end; gap: 10px; }
@media (max-width: 520px) { .grid { grid-template-columns: 1fr 1fr; } }
</style>
