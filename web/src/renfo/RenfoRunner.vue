<script setup>
// Lanceur de renfo, en plein écran : présentation, un exercice par écran avec le mannequin, séries et minuteurs,
// haut du corps en option, puis la séance est cochée dans le plan. Une séance à venir s'ouvre en aperçu.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { load, request } from '../lib/api'
import { range } from '../plan/meta'
import Icon from '../ui/Icon.vue'
import ExerciseStage from './ExerciseStage.vue'

const props = defineProps({ plan: Object, week: Number })
const emit = defineEmits(['close', 'saved'])

const renfo = ref(null)
const failed = ref('')
const root = ref(null)
const w = computed(() => props.plan.weeks.find((x) => x.n === props.week) ?? null)
const sess = computed(() => w.value?.sessions.find((x) => x.type === 'renfo') ?? null)
const spec = computed(() => sess.value?.renfo ?? null)
const workout = computed(() => (renfo.value && spec.value ? renfo.value.workouts[spec.value.workout] ?? null : null))
const mobility = computed(() => !!workout.value && !workout.value.exercises?.length)
const preview = computed(() => sess.value?.status === 'upcoming')
const note = computed(() => (spec.value?.note ? renfo.value?.notes?.[spec.value.note] : null))
const rest = computed(() => renfo.value?.rest_s ?? [60, 90])

// --- les étapes : présentation, exercices, haut du corps en option, fin ---------------------------
const upperPick = ref(null)
const steps = computed(() => {
  const wk = workout.value
  if (!wk) return []
  if (mobility.value) return [{ kind: 'intro' }, { kind: 'mobility' }, { kind: 'end' }]
  return [{ kind: 'intro' }, ...wk.exercises.map((id) => ({ kind: 'exercise', id })),
    ...(wk.upper?.length ? [{ kind: 'upper' }] : []), ...(upperPick.value ? [{ kind: 'exercise', id: upperPick.value, upper: true }] : []), { kind: 'end' }]
})
const index = ref(0)
const step = computed(() => steps.value[index.value] ?? { kind: 'intro' })
const exSteps = computed(() => steps.value.filter((s) => s.kind === 'exercise'))
const exNumber = computed(() => exSteps.value.indexOf(step.value) + 1)
const stepName = (s) => ({ intro: 'Présentation', upper: 'Haut du corps', mobility: 'Mobilité', end: 'Fin' })[s.kind] ?? renfo.value?.exercises[s.id]?.name

// --- doses de la semaine ----------------------------------------------------------------------------
const exercise = (id) => renfo.value.exercises[id]
const setsOf = (id) => exercise(id).sets ?? spec.value?.sets ?? 2
const pick = (by, n) => by[String(n)] ?? Object.values(by)[0]
const holdOf = (id) => (exercise(id).hold ? Number(pick(exercise(id).hold, setsOf(id))) : 0)
function dose(id) {
  const e = exercise(id)
  const what = e.hold ? `${holdOf(id)} s` : `${pick(e.reps, setsOf(id))}${e.unit ? ` ${e.unit}` : ''}`
  return `${setsOf(id)} × ${what}${e.side ? ` ${e.side}` : ''}`
}
const loadOf = (id) => (exercise(id).load_by_week ?? []).filter((x) => x.from <= props.week).at(-1)?.text ?? exercise(id).load
const loaded = (id) => /\d\s*kg/i.test(loadOf(id) ?? '')
const ex = computed(() => (step.value.kind === 'exercise' ? exercise(step.value.id) : null))

// --- séries, minuteurs, son ---------------------------------------------------------------------------
const done = reactive({})
const count = (id) => done[id] ?? 0
const complete = (id) => count(id) >= setsOf(id)
const started = ref(null)
const mobilityDone = ref(false)
const timer = ref(null) // { kind: rest | hold | switch | mobility, total, left, running, id, side, sides }
const sound = ref(localStorage.getItem('splinter-renfo-son') !== 'non')
watch(sound, (on) => localStorage.setItem('splinter-renfo-son', on ? 'oui' : 'non'))
let audio = null
function beep(freq = 880, ms = 160, gain = 0.18) {
  if (!sound.value || !audio) return
  const o = audio.createOscillator()
  const g = audio.createGain()
  o.frequency.value = freq
  g.gain.setValueAtTime(gain, audio.currentTime)
  g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + ms / 1000)
  o.connect(g).connect(audio.destination)
  o.start()
  o.stop(audio.currentTime + ms / 1000 + 0.02)
}
const buzz = (ms) => navigator.vibrate?.(ms)
const clock = (s) => { const n = Math.ceil(s); return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}` }

let last = performance.now()
function tick() {
  const now = performance.now()
  const t = timer.value
  if (t?.running) {
    const before = Math.ceil(t.left)
    t.left = Math.max(0, t.left - (now - last) / 1000)
    const after = Math.ceil(t.left)
    if (after !== before && after > 0 && after <= 3 && t.kind !== 'mobility') beep(660, 90, 0.12)
    if (t.left <= 0) finish(t)
  }
  last = now
}
const run = (kind, seconds, extra = {}) => { timer.value = { kind, total: seconds, left: seconds, running: true, ...extra }; last = performance.now() }
function finish(t) {
  beep(990, 260)
  buzz(250)
  if (t.kind === 'hold' && t.side + 1 < t.sides) return run('switch', 5, { id: t.id, side: t.side, sides: t.sides })
  if (t.kind === 'switch') return run('hold', holdOf(t.id), { id: t.id, side: t.side + 1, sides: t.sides })
  if (t.kind === 'hold') return setDone(t.id)
  if (t.kind === 'mobility') mobilityDone.value = true
  timer.value = null
}
function setDone(id) {
  done[id] = Math.min(setsOf(id), count(id) + 1)
  const lastOne = exSteps.value.at(-1)?.id === id && complete(id) && !steps.value.some((s) => s.kind === 'upper' && !upperPick.value)
  if (lastOne) { timer.value = null; return }
  beep(740, 120)
  run('rest', rest.value[0], { id })
}
const toggleSet = (id, k) => { done[id] = count(id) >= k ? k - 1 : k }
const hold = (id) => run('hold', holdOf(id), { id, side: 0, sides: exercise(id).side ? 2 : 1 })
const holding = computed(() => timer.value && ['hold', 'switch'].includes(timer.value.kind))
const sideName = (t) => (t.sides > 1 ? (t.side === 0 ? 'premier côté' : 'second côté') : '')
const setsDone = computed(() => Object.values(done).reduce((a, b) => a + b, 0))
const setsPlanned = computed(() => exSteps.value.reduce((a, s) => a + setsOf(s.id), 0))
const elapsed = () => (started.value ? Math.max(1, Math.round((Date.now() - started.value) / 60000)) : 0)

// --- navigation ---------------------------------------------------------------------------------------
let lock = null
async function wake() { try { lock = await navigator.wakeLock?.request('screen') } catch { lock = null } }
function start() {
  if (started.value) return
  started.value = Date.now()
  try { audio = new (window.AudioContext || window.webkitAudioContext)() } catch { audio = null }
  wake()
}
function goTo(i) {
  if (i > 0) start()
  if (holding.value) timer.value = null
  index.value = Math.max(0, Math.min(steps.value.length - 1, i))
  root.value?.querySelector('.body')?.scrollTo({ top: 0 })
}
const next = () => goTo(index.value + 1)
const prev = () => goTo(index.value - 1)
function pickUpper(id) { upperPick.value = id; goTo(index.value + 1) }
function skipUpper() { upperPick.value = null; goTo(steps.value.length - 1) }
const nextLabel = computed(() => {
  if (step.value.kind === 'intro') return "C'est parti"
  const after = steps.value[index.value + 1]
  if (!after || after.kind === 'end') return 'Terminer'
  if (after.kind === 'upper') return 'Suite'
  return 'Exercice suivant'
})
const ready = computed(() => step.value.kind === 'intro' || (step.value.kind === 'exercise' && complete(step.value.id)) || (step.value.kind === 'mobility' && mobilityDone.value))

// --- fin : enregistrement, fermeture ----------------------------------------------------------------
const saving = ref(false)
const saved = ref(false)
const saveError = ref('')
async function save() {
  saving.value = true
  saveError.value = ''
  try {
    const page = await request('plan/renfo', { method: 'POST', body: { week: props.week, minutes: mobility.value ? workout.value.minutes ?? elapsed() : elapsed(), done: { ...done }, upper: upperPick.value } })
    saved.value = true
    emit('saved', page)
  } catch (e) {
    saveError.value = e.message
  } finally {
    saving.value = false
  }
}
const askClose = ref(false)
function tryClose() {
  if (started.value && !saved.value && !preview.value && (setsDone.value || mobilityDone.value) && !askClose.value) { askClose.value = true; return }
  emit('close')
}
function onKey(e) {
  if (e.target.closest?.('input, select, textarea')) return
  if (e.key === 'Escape') tryClose()
  else if (e.key === 'ArrowRight' && index.value < steps.value.length - 1) next()
  else if (e.key === 'ArrowLeft' && index.value > 0) prev()
}
const onVisible = () => { if (document.visibilityState === 'visible' && started.value) wake() }
let interval = 0
onMounted(async () => {
  interval = setInterval(tick, 100)
  addEventListener('keydown', onKey)
  document.addEventListener('visibilitychange', onVisible)
  document.documentElement.classList.add('runner-open')
  root.value?.focus()
  try { renfo.value = await load('renfo') } catch (e) { failed.value = e.message }
})
onBeforeUnmount(() => {
  clearInterval(interval)
  removeEventListener('keydown', onKey)
  document.removeEventListener('visibilitychange', onVisible)
  document.documentElement.classList.remove('runner-open')
  lock?.release?.().catch(() => {})
  audio?.close?.().catch(() => {})
})
</script>

<template>
  <Teleport to="body">
    <div ref="root" class="runner" role="dialog" aria-modal="true" :aria-label="workout ? `${workout.name}, semaine ${week}` : 'Lanceur de renfo'" tabindex="-1">
      <header class="top">
        <div class="title">
          <span class="eyebrow">Semaine {{ week }}<template v-if="w"> · {{ range(w.start, w.end) }}</template><template v-if="preview"> · aperçu</template></span>
          <b>{{ workout?.name ?? 'Renfo' }}</b>
        </div>
        <ol v-if="steps.length" class="progress" aria-label="Étapes de la séance">
          <li v-for="(s, i) in steps" :key="i" :class="{ on: i === index, past: i < index }">
            <button type="button" :aria-label="`Étape ${i + 1} : ${stepName(s)}`" :aria-current="i === index ? 'step' : undefined" :title="stepName(s)" @click="goTo(i)" />
          </li>
        </ol>
        <button type="button" class="btn round ghost" :aria-label="sound ? 'Couper le son' : 'Activer le son'" :title="sound ? 'Son activé' : 'Son coupé'" @click="sound = !sound"><Icon :name="sound ? 'son' : 'muet'" :size="18" /></button>
        <button type="button" class="btn round" aria-label="Fermer le lanceur" @click="tryClose"><Icon name="close" :size="18" /></button>
      </header>

      <div v-if="askClose" class="confirm" role="alert">
        <span>La séance n'est pas cochée. Quitter quand même ?</span>
        <button type="button" class="btn ghost" @click="askClose = false">Continuer la séance</button>
        <button type="button" class="btn" @click="emit('close')">Quitter</button>
      </div>

      <main class="body" :class="step.kind">
        <p v-if="failed" class="msg down">{{ failed }}</p>
        <p v-else-if="!renfo" class="msg muted">Chargement des fiches…</p>
        <p v-else-if="!workout" class="msg muted">Pas de renfo prévu cette semaine.</p>

        <!-- présentation -->
        <section v-else-if="step.kind === 'intro'" class="sheet intro">
          <h2 class="grad">{{ workout.name }}</h2>
          <p class="muted lead">{{ workout.summary }}</p>
          <p v-if="preview" class="flag info"><Icon name="info" :size="16" />Aperçu : cette séance est prévue {{ range(w.start, w.end) }}. Tu pourras la cocher à ce moment-là.</p>
          <p v-else-if="sess.status === 'done'" class="flag ok"><Icon name="check" :size="16" />Déjà faite cette semaine. Tu peux la refaire, elle sera enregistrée une seconde fois.</p>
          <p v-if="note" class="flag warn"><Icon name="info" :size="16" />{{ note }}</p>
          <div class="cols">
            <div><h3 class="eyebrow">Échauffement</h3><p>{{ renfo.warmup }}</p></div>
            <div><h3 class="eyebrow">Matériel</h3><ul class="plain"><li v-for="e in renfo.equipment" :key="e">{{ e }}</li></ul></div>
          </div>
          <template v-if="!mobility">
            <h3 class="eyebrow">Au programme · repos {{ rest[0] }} à {{ rest[1] }} s entre les séries</h3>
            <ol class="program">
              <li v-for="(id, i) in workout.exercises" :key="id">
                <button type="button" @click="goTo(i + 1)">
                  <span class="n num">{{ i + 1 }}</span>
                  <span class="what"><b>{{ exercise(id).name }}</b><small class="muted">{{ dose(id) }} · {{ loadOf(id) }}</small></span>
                  <Icon name="next" :size="16" />
                </button>
              </li>
            </ol>
          </template>
          <details v-if="renfo.rules?.length" class="rules">
            <summary>Les règles du renfo</summary>
            <div v-for="r in renfo.rules" :key="r.title"><h4>{{ r.title }}</h4><ul><li v-for="item in r.items" :key="item">{{ item }}</li></ul></div>
          </details>
        </section>

        <!-- un exercice -->
        <section v-else-if="step.kind === 'exercise'" class="ex">
          <div class="stage-box"><ExerciseStage :exercise="step.id" :loaded="loaded(step.id)" /></div>
          <div class="info">
            <p class="eyebrow">Exercice {{ exNumber }} sur {{ exSteps.length }}<template v-if="step.upper"> · haut du corps</template></p>
            <h2>{{ ex.name }}</h2>
            <p class="dose"><b class="num">{{ dose(step.id) }}</b><span class="muted"> · {{ loadOf(step.id) }}</span></p>

            <div class="sets">
              <div class="dots" role="group" aria-label="Séries faites (touche pour corriger)">
                <button v-for="k in setsOf(step.id)" :key="k" type="button" class="dot num" :class="{ on: k <= count(step.id) }"
                        :aria-label="`Série ${k} : ${k <= count(step.id) ? 'faite' : 'à faire'}`" :aria-pressed="k <= count(step.id)" @click="toggleSet(step.id, k)">{{ k }}</button>
              </div>

              <div v-if="timer && (timer.kind === 'rest' || timer.id === step.id)" class="timer" :class="timer.kind">
                <span class="label">{{ timer.kind === 'rest' ? (complete(timer.id) ? 'Repos, puis exercice suivant' : 'Repos') : timer.kind === 'switch' ? 'Change de côté' : `Tiens la position${sideName(timer) ? ` · ${sideName(timer)}` : ''}` }}</span>
                <b class="num big" aria-live="off">{{ clock(timer.left) }}</b>
                <i class="track"><i :style="{ width: `${100 * (1 - timer.left / timer.total)}%` }" /></i>
                <span class="row">
                  <template v-if="timer.kind === 'rest'">
                    <button type="button" class="btn ghost" @click="timer.left += 15; timer.total += 15">+15 s</button>
                    <button type="button" class="btn" @click="timer = null">Passer</button>
                  </template>
                  <template v-else>
                    <button type="button" class="btn ghost" @click="timer.running = !timer.running"><Icon :name="timer.running ? 'pause' : 'play'" :size="15" />{{ timer.running ? 'Pause' : 'Reprendre' }}</button>
                    <button type="button" class="btn" @click="timer = null"><Icon name="stop" :size="15" />Arrêter</button>
                  </template>
                </span>
              </div>

              <template v-if="!holding">
                <p v-if="complete(step.id)" class="finished"><Icon name="check" :size="18" />Exercice terminé</p>
                <button v-else-if="ex.hold" type="button" class="btn primary go" @click="hold(step.id)">
                  <Icon name="play" :size="16" />Lancer le chrono · {{ holdOf(step.id) }} s{{ ex.side ? ' par côté' : '' }} · série {{ count(step.id) + 1 }}
                </button>
                <button v-else type="button" class="btn primary go" @click="setDone(step.id)">
                  <Icon name="check" :size="16" />Série {{ count(step.id) + 1 }} faite
                </button>
              </template>
            </div>

            <p class="muted">{{ ex.purpose }}</p>
            <ol class="how"><li v-for="s in ex.steps" :key="s">{{ s }}</li></ol>
            <p class="flag warn"><Icon name="info" :size="16" />{{ ex.watch }}</p>
          </div>
        </section>

        <!-- haut du corps, en option -->
        <section v-else-if="step.kind === 'upper'" class="sheet">
          <span class="eyebrow">En option</span>
          <h2>Haut du corps</h2>
          <p class="muted lead">{{ renfo.upper }}</p>
          <div class="choices">
            <button v-for="id in workout.upper" :key="id" type="button" class="choice" :class="{ on: upperPick === id }" @click="pickUpper(id)">
              <b>{{ exercise(id).name }}</b><small class="num">{{ dose(id) }} · {{ loadOf(id) }}</small><small class="muted">{{ exercise(id).purpose }}</small>
            </button>
          </div>
          <button type="button" class="btn ghost skip" @click="skipUpper">Je passe, la séance est finie</button>
        </section>

        <!-- mobilité -->
        <section v-else-if="step.kind === 'mobility'" class="sheet center">
          <h2>{{ workout.name }}</h2>
          <p class="muted lead">{{ workout.summary }}</p>
          <div v-if="timer?.kind === 'mobility'" class="timer mobility">
            <b class="num huge">{{ clock(timer.left) }}</b>
            <i class="track"><i :style="{ width: `${100 * (1 - timer.left / timer.total)}%` }" /></i>
            <span class="row">
              <button type="button" class="btn ghost" @click="timer.running = !timer.running"><Icon :name="timer.running ? 'pause' : 'play'" :size="15" />{{ timer.running ? 'Pause' : 'Reprendre' }}</button>
              <button type="button" class="btn" @click="timer = null; mobilityDone = true">C'est fait</button>
            </span>
          </div>
          <p v-else-if="mobilityDone" class="finished"><Icon name="check" :size="18" />Mobilité faite</p>
          <button v-else type="button" class="btn primary go" @click="start(); run('mobility', (workout.minutes ?? 15) * 60)"><Icon name="play" :size="16" />Lancer {{ workout.minutes ?? 15 }} minutes</button>
        </section>

        <!-- fin -->
        <section v-else class="sheet center end">
          <span class="badge" :class="{ ok: saved }"><Icon :name="saved ? 'check' : 'kb'" :size="34" /></span>
          <h2>{{ saved ? 'Séance cochée' : preview ? 'Fin de l\'aperçu' : 'Séance terminée' }}</h2>
          <p v-if="!mobility" class="muted">{{ setsDone }} série{{ setsDone > 1 ? 's' : '' }} sur {{ setsPlanned }}<template v-if="started"> · {{ elapsed() }} min</template></p>
          <ul v-if="!mobility" class="recap">
            <li v-for="s in exSteps" :key="s.id" :class="{ full: complete(s.id), none: !count(s.id) }">
              <Icon :name="complete(s.id) ? 'check' : count(s.id) ? 'temps' : 'close'" :size="15" /><span>{{ exercise(s.id).name }}</span><b class="num">{{ count(s.id) }}/{{ setsOf(s.id) }}</b>
            </li>
          </ul>
          <p v-if="preview" class="flag info"><Icon name="info" :size="16" />Aperçu : rien n'est enregistré. La séance pourra être cochée sa semaine venue.</p>
          <p v-if="saveError" class="down">{{ saveError }}</p>
          <div class="actions">
            <button v-if="!preview && !saved" type="button" class="btn primary" :disabled="saving" @click="save"><Icon name="check" :size="16" />Terminer et cocher la séance</button>
            <button type="button" class="btn" @click="emit('close')">{{ saved || preview ? 'Revenir au plan' : 'Fermer sans cocher' }}</button>
          </div>
        </section>
      </main>

      <footer v-if="workout" class="bar">
        <button type="button" class="btn ghost" :disabled="index === 0" @click="prev"><Icon name="prev" :size="16" />Précédent</button>
        <span class="small faint num">{{ index + 1 }} / {{ steps.length }}</span>
        <button v-if="step.kind !== 'end'" type="button" class="btn" :class="{ primary: ready }" @click="next">{{ nextLabel }}<Icon name="next" :size="16" /></button>
        <span v-else class="spacer" />
      </footer>
    </div>
  </Teleport>
</template>

<style scoped>
.runner { position: fixed; inset: 0; z-index: 70; display: flex; flex-direction: column; color: var(--ink); outline: none;
  background: radial-gradient(1200px 700px at 30% 40%, rgba(53, 215, 255, 0.07), transparent 60%), radial-gradient(900px 600px at 90% 10%, rgba(184, 243, 74, 0.05), transparent 60%), #03070d;
  animation: fade 0.25s; }
@keyframes fade { from { opacity: 0; } }
.top { flex: none; display: flex; align-items: center; gap: 12px; padding: 10px 16px; border-bottom: 1px solid var(--line); background: rgba(3, 8, 14, 0.8); }
.title { display: flex; flex-direction: column; min-width: 0; margin-right: auto; }
.title b { font-size: 18px; font-weight: 500; }
.progress { list-style: none; margin: 0; padding: 0; display: flex; gap: 5px; }
.progress button { display: block; width: 24px; height: 6px; padding: 0; border: 0; border-radius: 4px; background: rgba(126, 203, 255, 0.18); }
.progress .past button { background: color-mix(in srgb, var(--accent) 55%, transparent); }
.progress .on button { background: var(--accent); box-shadow: 0 0 10px var(--accent); }
.confirm { flex: none; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 16px; background: color-mix(in srgb, var(--warn) 12%, #03070d); border-bottom: 1px solid color-mix(in srgb, var(--warn) 40%, transparent); }
.confirm span { margin-right: auto; }
.body { flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; }
.body.exercise { overflow: hidden; }
.msg { padding: 40px; text-align: center; }

.sheet { max-width: 860px; margin: 0 auto; padding: 28px 22px 40px; display: flex; flex-direction: column; gap: 14px; }
.sheet.center { align-items: center; text-align: center; padding-top: 8vh; }
.sheet h2 { font-size: 34px; font-weight: 600; font-stretch: 112%; line-height: 1.1; }
.lead { font-size: 16px; }
.flag { display: flex; gap: 10px; align-items: flex-start; padding: 10px 14px; border-radius: 12px; font-size: 14.5px; text-align: left; }
.flag svg { flex: none; margin-top: 2px; }
.flag.info { background: rgba(53, 215, 255, 0.08); border: 1px solid rgba(53, 215, 255, 0.3); }
.flag.info svg { color: var(--accent-2); }
.flag.ok { background: color-mix(in srgb, var(--ok) 9%, transparent); border: 1px solid color-mix(in srgb, var(--ok) 35%, transparent); }
.flag.ok svg { color: var(--ok); }
.flag.warn { background: color-mix(in srgb, var(--warn) 8%, transparent); border: 1px solid color-mix(in srgb, var(--warn) 30%, transparent); }
.flag.warn svg { color: var(--warn); }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.cols h3, .sheet > h3 { margin-bottom: 6px; }
.plain { margin: 0; padding-left: 18px; color: var(--ink-2); display: flex; flex-direction: column; gap: 3px; }
.program { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.program button { width: 100%; display: flex; align-items: center; gap: 14px; padding: 10px 14px; border-radius: 14px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.55); text-align: left; color: inherit; transition: border-color 0.2s, background 0.2s; }
.program button:hover { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 7%, transparent); }
.program .n { width: 28px; height: 28px; flex: none; display: grid; place-items: center; border-radius: 50%; border: 1px solid var(--line-2); color: var(--accent); }
.what { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.what b { font-weight: 500; }
.rules { border: 1px solid var(--line); border-radius: 14px; padding: 10px 14px; }
.rules summary { cursor: pointer; color: var(--ink-2); }
.rules h4 { margin: 12px 0 4px; font-size: 14px; font-weight: 500; color: var(--accent); }
.rules ul { margin: 0; padding-left: 18px; color: var(--ink-2); display: flex; flex-direction: column; gap: 4px; font-size: 14px; }

.ex { height: 100%; display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(360px, 0.75fr); }
.stage-box { position: relative; min-height: 0; border-right: 1px solid var(--line); }
.info { min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 22px 24px 30px; display: flex; flex-direction: column; gap: 12px; }
.info h2 { font-size: 28px; font-weight: 600; font-stretch: 110%; line-height: 1.1; }
.dose b { font-size: 20px; font-weight: 500; color: var(--accent); }
.sets { display: flex; flex-direction: column; gap: 12px; padding: 14px; border-radius: 16px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.6); }
.dots { display: flex; gap: 8px; }
.dot { width: 38px; height: 38px; border-radius: 50%; border: 1px solid var(--line-2); background: none; color: var(--ink-3); font-size: 15px; transition: all 0.2s; }
.dot.on { background: var(--ok); border-color: var(--ok); color: #03131a; box-shadow: 0 0 14px -2px var(--ok); font-weight: 600; }
.go { min-height: 48px; font-size: 16px; }
.finished { display: flex; align-items: center; gap: 8px; color: var(--ok); font-size: 16px; }
.timer { display: flex; flex-direction: column; gap: 6px; }
.timer .label { color: var(--ink-2); font-size: 14px; }
.timer.hold .label, .timer.mobility .label { color: var(--accent); }
.big { font-size: 52px; font-weight: 600; line-height: 1; }
.huge { font-size: 88px; font-weight: 600; line-height: 1; }
.timer.rest .big { color: var(--accent-2); }
.timer.hold .big { color: var(--accent); text-shadow: 0 0 24px color-mix(in srgb, var(--accent) 60%, transparent); }
.track { display: block; height: 5px; border-radius: 4px; background: rgba(126, 203, 255, 0.14); overflow: hidden; }
.track i { display: block; height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); transition: width 0.1s linear; }
.row { display: flex; gap: 8px; flex-wrap: wrap; }
.timer.mobility { width: min(420px, 100%); align-items: center; }
.timer.mobility .track { width: 100%; }
.how { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 7px; }
.how li::marker { color: var(--accent); font-weight: 600; }

.choices { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
.choice { display: flex; flex-direction: column; gap: 4px; padding: 14px 16px; border-radius: 16px; border: 1px solid var(--line); background: rgba(6, 13, 23, 0.55); text-align: left; color: inherit; transition: border-color 0.2s, background 0.2s; }
.choice:hover, .choice.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 8%, transparent); }
.choice b { font-weight: 500; font-size: 16px; }
.skip { align-self: flex-start; }

.end .badge { width: 72px; height: 72px; display: grid; place-items: center; border-radius: 50%; border: 1px solid var(--line-2); color: var(--accent); }
.end .badge.ok { background: var(--ok); border-color: var(--ok); color: #03131a; box-shadow: 0 0 30px -4px var(--ok); }
.recap { list-style: none; margin: 0; padding: 0; width: min(460px, 100%); display: flex; flex-direction: column; gap: 4px; text-align: left; }
.recap li { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border-radius: 10px; background: rgba(6, 13, 23, 0.5); }
.recap span { flex: 1; min-width: 0; }
.recap .full svg { color: var(--ok); } .recap .none { opacity: 0.6; }
.actions { display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; }

.bar { flex: none; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 16px calc(10px + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); background: rgba(3, 8, 14, 0.88); backdrop-filter: blur(8px); }
.bar .btn { min-height: 44px; }
.spacer { width: 120px; }

@media (max-width: 860px) {
  .body.exercise { overflow-y: auto; }
  .ex { display: block; height: auto; }
  .stage-box { height: 42vh; height: 42svh; border-right: 0; border-bottom: 1px solid var(--line); }
  .info { overflow: visible; padding: 16px 16px 26px; }
  .info h2 { font-size: 23px; }
  .sheet { padding: 20px 16px 30px; }
  .sheet h2 { font-size: 27px; }
  .cols { grid-template-columns: 1fr; }
  .big { font-size: 44px; }
  .huge { font-size: 64px; }
  .spacer { width: 40px; }
}
@media (max-width: 560px) { .progress { display: none; } }
</style>
