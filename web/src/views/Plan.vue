<script setup>
// Le plan de la saison : où tu en es, la séance du jour, chaque semaine avec ce qui a été fait, les repères.
// Les séances se rapprochent toutes seules des activités Garmin ; chaque rapprochement se corrige à la main.
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { dataVersion, request } from '../lib/api'
import { go } from '../lib/router'
import ActivityModal from '../plan/ActivityModal.vue'
import AddModal from '../plan/AddModal.vue'
import PlanHero from '../plan/PlanHero.vue'
import RulesPanel from '../plan/RulesPanel.vue'
import SessionModal from '../plan/SessionModal.vue'
import TodayPanel from '../plan/TodayPanel.vue'
import WeekCard from '../plan/WeekCard.vue'
import WeekChart from '../plan/WeekChart.vue'
import RenfoRunner from '../renfo/RenfoRunner.vue'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'
import PageState from '../ui/PageState.vue'

const props = defineProps({ param: String }) // « renfo-3 » ouvre le lanceur de renfo de la semaine 3
const plan = shallowRef(null)
const error = ref('')
async function reload() {
  try {
    plan.value = await request('plan')
    error.value = ''
  } catch (e) {
    error.value = e.status ? `Impossible de charger le plan (${e.message}).` : `${e.message}.`
  }
}
onMounted(reload)
watch(dataVersion, reload)

const ahead = computed(() => plan.value.weeks.filter((w) => w.end >= plan.value.today))
const behind = computed(() => plan.value.weeks.filter((w) => w.end < plan.value.today).reverse())
const weekOf = (x) => plan.value.weeks.find((w) => w.n === x.week)

// --- corrections : chaque réponse du serveur est la page à jour --------------------------------------
const editing = ref(null)
const attaching = ref(null)
const adding = ref(null)
const busy = ref(false)
const failure = ref('')
async function change(path, method, body) {
  busy.value = true
  failure.value = ''
  try {
    plan.value = await request(path, { method, body })
    editing.value = attaching.value = adding.value = null
  } catch (e) {
    failure.value = e.message
  } finally {
    busy.value = false
  }
}
const edit = (x) => { editing.value = { session: x, week: weekOf(x) } }
const saveSession = (body) => change(`plan/seances/${editing.value.session.id}`, 'PUT', body)
const attach = (sid) => change(`plan/seances/${sid}`, 'PUT', { status: 'done', activity: attaching.value.entry.activity.id })
const setFree = (free) => change(`plan/activites/${attaching.value.entry.activity.id}`, 'PUT', { free })
const add = (body) => change('plan/ajouts', 'POST', body)
const remove = (added) => change(`plan/ajouts/${added.id}`, 'DELETE')

// --- lanceur de renfo : #/plan/renfo-<semaine> ---------------------------------------------------------
const runnerWeek = computed(() => { const m = /^renfo-(\d{1,2})$/.exec(props.param ?? ''); return m ? Number(m[1]) : null })
const openRenfo = (n) => go(`plan/renfo-${n}`)
const saved = (page) => { plan.value = page }
</script>

<template>
  <div>
    <PageState v-if="!plan" :error="error" />
    <div v-else-if="plan.missing" class="page">
      <HudPanel class="span-12" title="Pas encore de plan">
        <p class="muted">Dépose ton plan (plan.json) et tes fiches de renfo (renfo.json) dans le dossier « plan » des données de Splinter, puis recharge la page.</p>
      </HudPanel>
    </div>
    <div v-else class="page">
      <PlanHero class="span-12" :plan="plan" />
      <TodayPanel class="span-6" :plan="plan" @renfo="openRenfo" @edit="edit" />
      <WeekChart class="span-6" :plan="plan" />

      <div class="section">
        <h2>{{ plan.current ? 'Cette semaine et la suite' : 'Les semaines du plan' }}</h2>
        <p class="small">Les sorties Garmin se rangent toutes seules. Touche une séance pour corriger.</p>
      </div>
      <WeekCard v-for="(w, i) in ahead" :key="w.n" class="span-6" :week="w" :today="plan.today" :current="w.n === plan.current" :off-label="plan.off_plan?.label" :delay="Math.min(i, 6) * 40"
                @edit="edit" @extra="(e) => (attaching = { entry: e, week: w })" @add="adding = w" @remove="remove" @renfo="openRenfo" />
      <template v-if="behind.length">
        <div class="section"><h2>Semaines passées</h2><p class="small">La plus récente d'abord</p></div>
        <WeekCard v-for="w in behind" :key="w.n" class="span-6" :week="w" :today="plan.today" :off-label="plan.off_plan?.label"
                  @edit="edit" @extra="(e) => (attaching = { entry: e, week: w })" @add="adding = w" @remove="remove" @renfo="openRenfo" />
      </template>

      <div class="section"><h2>Repères</h2><p class="small">Les allures et les règles du plan</p></div>
      <RulesPanel :paces="plan.paces" :note="plan.pace_note" :rules="plan.rules" />
    </div>

    <SessionModal v-if="editing" :session="editing.session" :week="editing.week" :today="plan.today" :busy="busy" @close="editing = null" @save="saveSession" />
    <ActivityModal v-if="attaching" :entry="attaching.entry" :week="attaching.week" :today="plan.today" :busy="busy" @close="attaching = null" @attach="attach" @free="setFree" />
    <AddModal v-if="adding" :week="adding" :today="plan.today" :busy="busy" @close="adding = null" @save="add" />
    <RenfoRunner v-if="plan && !plan.missing && runnerWeek" :key="runnerWeek" :plan="plan" :week="runnerWeek" @close="go('plan')" @saved="saved" />
    <Teleport to="body">
      <p v-if="failure" class="toast" role="alert"><Icon name="info" :size="16" />{{ failure }}<button type="button" class="btn ghost round" aria-label="Fermer le message" @click="failure = ''"><Icon name="close" :size="15" /></button></p>
    </Teleport>
  </div>
</template>

<style scoped>
.toast { position: fixed; left: 50%; bottom: calc(86px + env(safe-area-inset-bottom)); transform: translateX(-50%); z-index: 95; display: flex; align-items: center; gap: 10px; max-width: min(92vw, 560px);
  padding: 8px 8px 8px 16px; border-radius: 14px; background: color-mix(in srgb, var(--bad) 16%, #060b12); border: 1px solid color-mix(in srgb, var(--bad) 50%, transparent); box-shadow: 0 18px 40px -16px #000; }
.toast svg { flex: none; color: var(--bad); }
</style>
