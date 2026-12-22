<script setup>
// Une activité qui n'est dans aucune séance : la rattacher à une séance de la semaine, ou la laisser hors plan.
import { computed, ref } from 'vue'
import Icon from '../ui/Icon.vue'
import Modal from '../ui/Modal.vue'
import { actLine, longDay, mins, statusText, typeOf, when } from './meta'

const props = defineProps({ entry: Object, week: Object, today: String, busy: Boolean })
const emit = defineEmits(['close', 'attach', 'free'])
const a = computed(() => props.entry.activity)
const choice = ref(null)
const sessions = computed(() => props.week.sessions.filter((x) => x.type !== 'repos'))
</script>

<template>
  <Modal :title="`Activité du ${longDay(a.date)}`" @close="emit('close')">
    <p class="muted"><b>{{ a.name || 'Activité' }}</b> · {{ actLine(a) }}</p>
    <p class="small faint">
      <template v-if="entry.kind === 'off'">Sortie du jour hors plan : elle n'est jamais rapprochée d'une séance, sauf si tu la rattaches ici.</template>
      <template v-else-if="entry.free">Tu l'as laissée hors plan : elle n'est rapprochée d'aucune séance.</template>
      <template v-else>Aucune séance prévue ne lui correspond (jour ou durée trop éloignés) : elle compte comme une séance en plus.</template>
    </p>

    <fieldset>
      <legend class="eyebrow">Rattacher à une séance</legend>
      <label v-for="x in sessions" :key="x.id" class="opt" :style="{ '--t': typeOf(x.type).color }">
        <input v-model="choice" type="radio" :value="x.id">
        <Icon class="type" :name="typeOf(x.type).icon" :size="16" />
        <span><b>{{ x.label }}</b> <small class="faint">{{ when(x) }}<template v-if="x.minutes"> · {{ mins(x.minutes) }}</template> · {{ statusText(x, today).toLowerCase() }}</small>
          <small class="muted">{{ x.text }}</small></span>
      </label>
    </fieldset>

    <div class="actions">
      <button v-if="entry.kind !== 'off'" type="button" class="btn ghost" :disabled="busy" @click="emit('free', !entry.free)">
        {{ entry.free ? 'Rendre au rapprochement automatique' : 'Laisser hors plan' }}
      </button>
      <span class="grow" />
      <button type="button" class="btn ghost" @click="emit('close')">Annuler</button>
      <button type="button" class="btn primary" :disabled="busy || !choice" @click="emit('attach', choice)">Rattacher</button>
    </div>
  </Modal>
</template>

<style scoped>
fieldset { border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; max-height: 46vh; overflow-y: auto; }
legend { margin-bottom: 6px; }
.opt { display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); cursor: pointer; transition: border-color 0.2s, background 0.2s; }
.opt:hover { border-color: var(--line-2); }
.opt:has(input:checked) { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 9%, transparent); }
.opt input { margin-top: 4px; accent-color: var(--accent); }
.opt .type { color: var(--t); flex: none; margin-top: 3px; }
.opt span { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.opt b { font-weight: 500; }
.opt small { font-size: 12.5px; }
.actions { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.grow { flex: 1; }
</style>
