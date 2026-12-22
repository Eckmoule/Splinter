<script setup>
// Aujourd'hui : la ou les séances du jour, le renfo de la semaine, et le feu du matin (règles du plan).
import { computed } from 'vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import { TYPE_NAMES, actLine, longDay, mins, statusText, typeOf, when } from './meta'

const props = defineProps({ plan: Object })
const emit = defineEmits(['renfo', 'edit'])
const p = computed(() => props.plan)
const today = computed(() => p.value.today)
const all = computed(() => p.value.weeks.flatMap((w) => w.sessions))
const week = computed(() => p.value.weeks.find((w) => w.n === p.value.current) ?? null)
const before = computed(() => p.value.days_to_start > 0)
const first = computed(() => p.value.weeks[0]?.sessions ?? [])
const todays = computed(() => (week.value?.sessions ?? []).filter((x) => x.window[0] <= today.value && today.value <= x.window[1] && !(x.flex && x.status === 'done' && x.log?.date !== today.value)))
const next = computed(() => all.value.find((x) => x.id === p.value.next && !todays.value.includes(x)) ?? null)
const ready = computed(() => p.value.readiness)
const matters = computed(() => ready.value && todays.value.some((x) => ready.value.for.includes(x.type) && x.status !== 'done'))
const failing = computed(() => (ready.value?.checks ?? []).filter((c) => c.ok === false))
// séances concernées par le feu : celles que le plan liste (checks.morning.for)
const hard = computed(() => [...new Set((ready.value?.for ?? []).map((t) => (TYPE_NAMES[t] ?? t).toLowerCase()))])
const listed = (word) => (hard.value.length > 1 ? `${hard.value.slice(0, -1).join(', ')} ${word} ${hard.value.at(-1)}` : hard.value[0] ?? 'séances dures')
const verdict = computed(() => {
  if (!ready.value) return null
  if (ready.value.ok === true) return { cls: 'ok', icon: 'check', text: `Feu vert : ${listed('ou')} possible${hard.value.length === 1 ? '' : 's'} aujourd'hui.` }
  if (ready.value.ok === false) return { cls: 'stop', icon: 'info', text: `Feu orange : ${listed('et')} à éviter aujourd'hui.` }
  return { cls: 'wait', icon: 'temps', text: 'Données du jour incomplètes : synchronise ta montre pour avoir le feu du matin.' }
})
const canLaunch = (x) => x.type === 'renfo' && x.renfo && x.status !== 'done'
</script>

<template>
  <HudPanel title="Aujourd'hui" :subtitle="longDay(today)" :delay="60" class="today">
    <template v-if="before">
      <div class="countdown">
        <b class="num grad">{{ p.days_to_start }}</b>
        <span><strong>jour{{ p.days_to_start > 1 ? 's' : '' }} avant le début du plan</strong><small class="muted">{{ longDay(p.start) }}</small></span>
      </div>
      <p class="eyebrow">Première semaine</p>
      <ul class="list">
        <li v-for="x in first" :key="x.id" :style="{ '--t': typeOf(x.type).color }">
          <Icon class="type" :name="typeOf(x.type).icon" :size="18" />
          <span class="main"><b>{{ x.label }}</b> <small class="faint">{{ when(x) }}<template v-if="x.minutes"> · {{ mins(x.minutes) }}</template></small><small class="muted">{{ x.text }}</small></span>
          <button v-if="canLaunch(x)" type="button" class="btn" @click="emit('renfo', x.week)"><Icon name="play" :size="14" />Aperçu</button>
        </li>
      </ul>
    </template>

    <template v-else-if="week">
      <ul v-if="todays.length" class="list">
        <li v-for="x in todays" :key="x.id" :class="x.status" :style="{ '--t': typeOf(x.type).color }">
          <Icon class="type" :name="typeOf(x.type).icon" :size="20" />
          <button type="button" class="main plain" @click="emit('edit', x)">
            <b>{{ x.label }}</b> <small class="faint">{{ statusText(x, today) }}<template v-if="x.minutes"> · {{ mins(x.minutes) }}</template></small>
            <small class="muted">{{ x.text }}</small>
            <small v-if="x.activity" class="did"><Icon name="check" :size="13" />{{ actLine(x.activity) }}</small>
            <small v-if="x.moved" class="note"><Icon name="info" :size="13" />{{ x.moved }}</small>
          </button>
          <button v-if="canLaunch(x)" type="button" class="btn primary" @click="emit('renfo', x.week)"><Icon name="play" :size="14" />Lancer le renfo</button>
          <Icon v-else-if="x.status === 'done'" class="ok" name="check" :size="20" />
        </li>
      </ul>
      <p v-else class="muted">Rien de prévu aujourd'hui.</p>
      <p v-if="next" class="next small"><span class="faint">Ensuite :</span> <b>{{ next.label }}</b>, {{ when(next).toLowerCase() }}<template v-if="next.minutes"> · {{ mins(next.minutes) }}</template></p>
    </template>
    <p v-else class="muted">Le plan est terminé : {{ p.totals.done }} séances faites sur {{ p.totals.sessions }}.</p>

    <div v-if="ready && !before" class="ready" :class="[verdict.cls, { matters }]">
      <p class="verdict"><Icon :name="verdict.icon" :size="18" />{{ verdict.text }}</p>
      <ul class="checks">
        <li v-for="c in ready.checks" :key="c.key" :class="c.ok === true ? 'up' : c.ok === false ? 'down' : 'faint'">
          <span class="small faint">{{ c.label }}</span>
          <b class="num">{{ c.value ?? '–' }}<small v-if="c.unit && c.value != null"> {{ c.unit }}</small></b>
          <small>{{ c.rule }}</small>
        </li>
      </ul>
      <p v-if="failing.length && matters" class="small muted">À revoir : {{ failing.map((c) => c.label.toLowerCase()).join(', ') }}.</p>
    </div>
  </HudPanel>
</template>

<style scoped>
.today { gap: 14px; }
.countdown { display: flex; align-items: center; gap: 16px; }
.countdown b { font-size: 72px; font-weight: 600; line-height: 0.95; }
.countdown span { display: flex; flex-direction: column; }
.countdown strong { font-size: 20px; font-weight: 500; }
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.list li { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 14px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.45); }
.list li.done { border-color: color-mix(in srgb, var(--ok) 40%, transparent); }
.type { color: var(--t); flex: none; }
.main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; text-align: left; }
.plain { border: 0; background: none; padding: 0; color: inherit; }
.main b { font-weight: 500; font-size: 16px; }
.did { display: flex; gap: 6px; align-items: center; color: var(--ok); }
.note { display: flex; gap: 6px; align-items: flex-start; color: var(--warn); }
.ok { color: var(--ok); flex: none; }
.next b { font-weight: 500; }
.ready { display: flex; flex-direction: column; gap: 10px; padding: 14px 16px; border-radius: 16px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.5); }
.ready.matters.ok { border-color: color-mix(in srgb, var(--ok) 50%, transparent); }
.ready.matters.stop { border-color: color-mix(in srgb, var(--warn) 60%, transparent); }
.verdict { display: flex; gap: 10px; align-items: flex-start; font-size: 15px; }
.verdict svg { flex: none; margin-top: 2px; }
.ok .verdict svg { color: var(--ok); } .stop .verdict svg { color: var(--warn); } .wait .verdict svg { color: var(--ink-3); }
.checks { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.checks li { display: flex; flex-direction: column; gap: 1px; }
.checks b { font-size: 22px; font-weight: 500; }
.checks small { font-size: 12px; }
.checks .up b { color: var(--ok); } .checks .down b { color: var(--bad); }
@media (max-width: 520px) { .list li { flex-wrap: wrap; } .list li > .btn { flex: 1 0 100%; } .countdown b { font-size: 56px; } }
</style>
