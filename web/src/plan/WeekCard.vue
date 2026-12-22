<script setup>
// Une semaine du plan : séances prévues et ce qui a été fait, sorties en plus, temps de course prévu et réalisé.
import { computed } from 'vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import { KIND_COLORS, actLine, mins, range, shortDay, statusText, typeOf, when } from './meta'

const props = defineProps({ week: Object, today: String, current: Boolean, offLabel: String, delay: Number })
const emit = defineEmits(['edit', 'extra', 'add', 'remove', 'renfo'])
const w = computed(() => props.week)
const color = computed(() => KIND_COLORS[w.value.kind] ?? KIND_COLORS.normal)
const started = computed(() => w.value.start <= props.today)
const fill = computed(() => Math.min(100, (100 * w.value.done_min) / Math.max(1, w.value.planned_min)))
const STATE_ICON = { done: 'check', missed: 'close', skipped: 'close', open: 'temps', upcoming: 'temps' }
const canLaunch = (x) => x.type === 'renfo' && x.renfo && x.status !== 'done'
</script>

<template>
  <HudPanel :id="`semaine-${w.n}`" class="week" :class="{ now: current, past: w.end < today }" :delay="delay" :style="{ '--k': color }">
    <header class="head">
      <div>
        <h3><span class="n">Semaine {{ w.n }}</span><span class="faint small">{{ range(w.start, w.end) }}</span></h3>
        <span v-if="w.label || current" class="tags">
          <i v-if="current" class="tag now">Cette semaine</i>
          <i v-if="w.label" class="tag">{{ w.label }}</i>
        </span>
      </div>
      <div class="time num" :title="`Temps de course : ${mins(w.done_min)} sur ${mins(w.planned_min)} prévues${w.off_min ? `, plus ${mins(w.off_min)} hors plan` : ''}`">
        <b>{{ started ? mins(w.done_min) : '–' }}</b><span class="faint"> / {{ mins(w.planned_min) }}</span>
        <small v-if="w.off_min" class="faint">+ {{ mins(w.off_min) }} hors plan</small>
      </div>
    </header>
    <div class="bar" role="img" :aria-label="`Temps de course fait : ${mins(w.done_min)} sur ${mins(w.planned_min)}`"><i :style="{ width: `${started ? fill : 0}%` }" /></div>
    <p v-if="w.moved" class="moved small"><Icon name="info" :size="15" /> Sortie du {{ w.moved.day }} chargée ({{ w.moved.why }}) : {{ w.moved.text }}.</p>

    <ul class="list">
      <li v-for="x in w.sessions" :key="x.id" class="item" :class="x.status" :style="{ '--t': typeOf(x.type).color }">
        <button type="button" class="row" :aria-label="`${x.label}, ${when(x)} : ${statusText(x, today)}. Corriger`" @click="emit('edit', x)">
          <span class="state" :title="statusText(x, today)"><Icon :name="STATE_ICON[x.status]" :size="15" /></span>
          <span class="main">
            <span class="line">
              <Icon class="type" :name="typeOf(x.type).icon" :size="16" />
              <b>{{ x.label }}</b>
              <span class="faint small when">{{ when(x) }}</span>
              <span v-if="x.minutes" class="num small mins">{{ mins(x.minutes) }}</span>
            </span>
            <span class="text small muted">{{ x.text }}</span>
            <span v-if="x.activity" class="did small"><Icon name="check" :size="13" />{{ actLine(x.activity) }}<em v-if="x.source === 'manuel'" class="faint"> · corrigé</em></span>
            <span v-else-if="x.log" class="did small"><Icon name="check" :size="13" />Faite dans le lanceur, {{ shortDay(x.log.date) }}<template v-if="x.log.minutes"> · {{ mins(x.log.minutes) }}</template></span>
            <span v-else-if="x.status === 'done' && x.source === 'manuel'" class="did small"><Icon name="check" :size="13" />Cochée à la main</span>
            <span v-else-if="x.status === 'skipped'" class="faint small">Marquée « pas faite »</span>
            <span v-for="n in x.notes" :key="n" class="note small"><Icon name="info" :size="13" />{{ n }}</span>
            <span v-if="x.moved && w.moved" class="note small"><Icon name="info" :size="13" />Déplacée par la règle du {{ w.moved.day }}</span>
          </span>
        </button>
        <button v-if="canLaunch(x)" type="button" class="btn launch" :class="{ primary: x.status === 'open' }" @click="emit('renfo', w.n)">
          <Icon name="play" :size="14" />{{ x.status === 'upcoming' ? 'Aperçu' : 'Lancer' }}
        </button>
      </li>
    </ul>

    <ul v-if="w.extras.length" class="extras">
      <li v-for="(e, i) in w.extras" :key="e.activity?.id ?? e.added?.id ?? i" :class="e.kind">
        <button v-if="e.activity" type="button" class="row" :aria-label="`Activité du ${shortDay(e.activity.date)} : rattacher à une séance`" @click="emit('extra', e)">
          <Icon :name="e.kind === 'off' ? 'route' : e.activity.strength ? 'kb' : e.activity.run ? 'plus' : 'zap'" :size="15" />
          <span class="small"><b>{{ e.kind === 'off' ? offLabel || 'Hors plan' : e.kind === 'other' ? e.activity.name || 'Autre activité' : e.free ? 'Hors plan' : 'En plus' }}</b>
            <span class="muted"> · {{ actLine(e.activity) }}</span></span>
        </button>
        <span v-else class="row static">
          <Icon :name="typeOf(e.added.type).icon" :size="15" />
          <span class="small"><b>{{ e.added.title || 'Séance ajoutée' }}</b><span class="muted"> · {{ shortDay(e.added.date) }}<template v-if="e.added.minutes"> · {{ mins(e.added.minutes) }}</template></span></span>
          <button v-if="e.added.id" type="button" class="btn ghost round small-btn" aria-label="Retirer cette séance ajoutée" @click="emit('remove', e.added)"><Icon name="trash" :size="15" /></button>
        </span>
      </li>
    </ul>

    <button v-if="started" type="button" class="btn ghost add" @click="emit('add', w)"><Icon name="plus" :size="15" />Ajouter une séance</button>
  </HudPanel>
</template>

<style scoped>
.week { gap: 10px; }
.week.now { border-color: color-mix(in srgb, var(--accent) 55%, transparent); box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent) 30%, transparent), 0 26px 60px -34px #000; }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
h3 { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; font-size: 17px; font-weight: 500; }
.tags { display: flex; gap: 6px; margin-top: 4px; flex-wrap: wrap; }
.tag { font-style: normal; font-size: 12px; padding: 1px 9px; border-radius: 999px; color: var(--k); border: 1px solid color-mix(in srgb, var(--k) 45%, transparent); background: color-mix(in srgb, var(--k) 10%, transparent); }
.tag.now { color: #03131a; background: linear-gradient(95deg, var(--accent), var(--accent-2)); border-color: transparent; font-weight: 600; }
.time { text-align: right; white-space: nowrap; display: flex; flex-direction: column; line-height: 1.25; }
.time b { font-size: 17px; font-weight: 500; }
.time small { font-size: 12px; }
.bar { height: 5px; border-radius: 5px; background: color-mix(in srgb, var(--k) 14%, transparent); overflow: hidden; }
.bar i { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--k) 70%, #fff 0%), var(--k)); box-shadow: 0 0 10px var(--k); transition: width 0.6s; }
.moved { display: flex; gap: 8px; align-items: flex-start; padding: 8px 10px; border-radius: 10px; color: var(--warn); background: color-mix(in srgb, var(--warn) 8%, transparent); border: 1px solid color-mix(in srgb, var(--warn) 30%, transparent); }
.moved svg { flex: none; margin-top: 2px; }
.list, .extras { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; }
.item { display: flex; align-items: center; gap: 8px; border-radius: 12px; transition: background 0.2s; }
.item:hover { background: rgba(126, 203, 255, 0.05); }
.row { flex: 1; min-width: 0; display: flex; align-items: flex-start; gap: 10px; padding: 8px 6px; border: 0; background: none; text-align: left; border-radius: 12px; color: inherit; }
.row.static { cursor: default; align-items: center; }
.state { flex: none; width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; margin-top: 1px; border: 1px solid var(--line-2); color: var(--ink-3); }
.done .state { color: #03131a; background: var(--ok); border-color: var(--ok); box-shadow: 0 0 12px -2px var(--ok); }
.missed .state { color: var(--bad); border-color: color-mix(in srgb, var(--bad) 60%, transparent); }
.skipped .state { color: var(--ink-3); }
.open .state { color: var(--accent); border-color: var(--accent); box-shadow: 0 0 12px -3px var(--accent); animation: pulse 2s infinite; }
.main { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 2px; }
.line { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.line b { font-weight: 500; }
.type { color: var(--t); flex: none; }
.mins { margin-left: auto; color: var(--ink-2); }
.missed .line b, .skipped .line b { color: var(--ink-2); }
.past .upcoming, .missed .text, .skipped .text { opacity: 0.8; }
.text { display: block; }
.did { display: flex; align-items: center; gap: 6px; color: var(--ok); }
.did svg { flex: none; }
.note { display: flex; align-items: flex-start; gap: 6px; color: var(--warn); }
.note svg { flex: none; margin-top: 2px; }
.launch { flex: none; min-height: 32px; padding: 4px 12px; font-size: 13px; gap: 6px; margin-right: 4px; }
.extras { border-top: 1px dashed var(--line); padding-top: 6px; }
.extras li { display: flex; }
.extras .row { align-items: center; padding: 6px; color: var(--ink-2); }
.extras .row:hover { background: rgba(126, 203, 255, 0.05); }
.extras .off { opacity: 0.75; }
.extras b { font-weight: 500; color: var(--ink); }
.small-btn { width: 30px; min-height: 30px; margin-left: auto; }
.add { align-self: flex-start; font-size: 13px; min-height: 30px; padding: 4px 8px; color: var(--ink-3); }
.add:hover { color: var(--ink); }
</style>
