<script setup>
// Corriger une séance : rapprochement automatique, faite avec une activité de la semaine, faite sans montre, ou pas faite.
import { computed, ref } from 'vue'
import Icon from '../ui/Icon.vue'
import Modal from '../ui/Modal.vue'
import { actLine, longDay, mins, statusText, weekActivities, when } from './meta'

const props = defineProps({ session: Object, week: Object, today: String, busy: Boolean })
const emit = defineEmits(['close', 'save'])
const x = computed(() => props.session)
const activities = computed(() => weekActivities(props.week))
const initial = x.value.source === 'manuel' ? (x.value.activity ? `a${x.value.activity.id}` : x.value.status) : 'auto'
const choice = ref(initial)
const title = computed(() => `${x.value.label} · ${x.value.flex || x.value.day === 'we' ? when(x.value).toLowerCase() : longDay(x.value.date)}`)
const now = computed(() => {
  const v = x.value
  if (v.source === 'manuel') return v.activity ? 'Rattachée à la main à cette activité.' : v.status === 'done' ? 'Cochée à la main, sans activité.' : 'Marquée « pas faite ».'
  if (v.source === 'lanceur') return 'Faite dans le lanceur de renfo.'
  if (v.activity) return 'Rapprochée automatiquement de cette activité.'
  return `${statusText(v, props.today)} : aucune activité rapprochée pour l'instant.`
})
function save() {
  const c = choice.value
  emit('save', c.startsWith('a') ? { status: 'done', activity: Number(c.slice(1)) } : { status: c, activity: null })
}
</script>

<template>
  <Modal :title="title" @close="emit('close')">
    <div class="plan">
      <p class="muted">{{ x.text }}</p>
      <p v-if="x.minutes" class="small faint">Prévu : {{ mins(x.minutes) }}</p>
    </div>
    <p class="small state"><Icon name="info" :size="15" />{{ now }}<template v-if="x.activity"> {{ actLine(x.activity) }}.</template></p>

    <fieldset>
      <legend class="eyebrow">Corriger</legend>
      <label class="opt"><input v-model="choice" type="radio" value="auto"><span><b>Automatique</b><small class="faint">Splinter rapproche tout seul cette séance d'une activité de la semaine</small></span></label>
      <label v-for="a in activities" :key="a.id" class="opt"><input v-model="choice" type="radio" :value="`a${a.id}`"><span><b>Faite avec cette activité</b><small class="muted">{{ actLine(a) }}<template v-if="a.name"> · {{ a.name }}</template></small></span></label>
      <label class="opt"><input v-model="choice" type="radio" value="done"><span><b>Faite, sans activité enregistrée</b><small class="faint">Par exemple sans la montre</small></span></label>
      <label class="opt"><input v-model="choice" type="radio" value="skipped"><span><b>Pas faite</b><small class="faint">Comptée comme manquée, même si une sortie lui ressemble</small></span></label>
    </fieldset>

    <div class="actions">
      <button type="button" class="btn ghost" @click="emit('close')">Annuler</button>
      <button type="button" class="btn primary" :disabled="busy || choice === initial" @click="save">Enregistrer</button>
    </div>
  </Modal>
</template>

<style scoped>
.plan { display: flex; flex-direction: column; gap: 4px; }
.state { display: flex; gap: 8px; align-items: flex-start; color: var(--ink-2); padding: 10px 12px; border-radius: 12px; background: rgba(126, 203, 255, 0.06); }
.state svg { flex: none; margin-top: 2px; color: var(--accent); }
fieldset { border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; max-height: 46vh; overflow-y: auto; }
legend { margin-bottom: 6px; }
.opt { display: flex; gap: 12px; align-items: flex-start; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); cursor: pointer; transition: border-color 0.2s, background 0.2s; }
.opt:hover { border-color: var(--line-2); }
.opt:has(input:checked) { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 9%, transparent); }
.opt input { margin-top: 4px; accent-color: var(--accent); }
.opt span { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.opt b { font-weight: 500; }
.opt small { font-size: 12.5px; }
.actions { display: flex; justify-content: flex-end; gap: 10px; }
</style>
