<script setup>
// Plan d'entraînement : le plan déposé sur le Drive (Data/SplinterDrive/plan_entrainement), confronté
// aux sorties réellement faites. Les séances n'ont pas de jour imposé : l'API les associe aux sorties
// de la semaine par type (sortie longue, seuil, endurance).
import { computed, inject, onMounted, ref, watch } from 'vue'
import Card from '../kit/components/Card.vue'
import ChartBox from '../kit/components/ChartBox.vue'
import InfoTip from '../kit/components/InfoTip.vue'
import KpiCard from '../kit/components/KpiCard.vue'
import { groupedBarOption } from '../kit/lib/charts'
import { MONTHS, duration, num } from '../kit/lib/format'

const TYPES = {
  ef: 'Endurance (EF)',
  ef_lignes_droites: 'EF + lignes droites',
  longue: 'Sortie longue',
  seuil: 'Seuil',
  seuil_optionnel: 'Seuil (optionnel)',
  course: 'Course',
}
const STATUS = {
  fait: { label: 'Faite', color: 'var(--good)' },
  raccourcie: { label: 'Raccourcie', color: 'var(--warn)' },
  manqué: { label: 'Manquée', color: 'var(--bad)' },
  'à faire': { label: 'À faire', color: 'var(--ink-muted)' },
}
const SIGNAL = { ok: 'var(--good)', attention: 'var(--warn)', alerte: 'var(--bad)' }

const data = ref(null)
const error = ref('')

async function load() {
  try {
    const res = await fetch('/api/plan')
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    data.value = await res.json()
  } catch (e) {
    error.value = `Impossible de charger le plan (${e.message}).`
  }
}
onMounted(load)
watch(inject('dataVersion'), load) // après une mise à jour des données

const day = (iso) => {
  const d = new Date(`${iso}T12:00:00`)
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`
}
const minutes = (m) => (m == null ? '–' : duration(m * 60))
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : '')
const plan = computed(() => data.value?.plan)
const weeks = computed(() => data.value?.weeks ?? [])
const current = computed(() => weeks.value.find((w) => w.en_cours))
const daysTo = (iso) => Math.round((new Date(`${iso}T12:00:00`) - new Date(`${data.value.today}T12:00:00`)) / 86400000)
const nextEvent = computed(() => (plan.value?.evenements ?? []).find((e) => e.date >= data.value.today))
const eventsIn = (w) => (plan.value?.evenements ?? []).filter((e) => e.date >= w.debut && e.date <= w.fin)
const sessionById = (w, id) => w.seances.find((s) => s.id === id)
const doneCount = (w) => w.seances.filter((s) => s.run).length

const volumeChart = computed(() => {
  const ws = weeks.value
  return (t) =>
    groupedBarOption(t, {
      labels: ws.map((w) => `S${w.numero}`),
      series: [
        { name: 'Prévu', values: ws.map((w) => w.duree_totale_min), color: t.axis },
        { name: 'Couru', values: ws.map((w) => (w.debut <= data.value.today ? w.minutes_faites : null)), color: t.series[0] },
      ],
      format: minutes,
      title: (label) => {
        const w = ws.find((x) => `S${x.numero}` === label)
        return `Semaine ${w.numero} · ${day(w.debut)} – ${day(w.fin)} · ${w.phase}`
      },
    })
})
</script>

<template>
  <div class="page">
    <header class="page-title">
      <h2>Plan d'entraînement</h2>
      <span v-if="plan">{{ plan.objectif?.nom }} · fichier {{ data.file }} (mis à jour le {{ day(plan.mis_a_jour) }})</span>
    </header>

    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="!data" class="muted">Chargement…</p>
    <Card v-else-if="!plan" title="Aucun plan trouvé">
      <p class="muted">
        Déposer un plan au format JSON dans le dossier <code>plan_entrainement</code> du Drive Splinter
        ({{ data.folder }}).
      </p>
    </Card>

    <template v-else>
      <section class="kpis">
        <KpiCard
          :label="plan.objectif.nom"
          :value="`J-${data.days_to_goal}`"
          :note="`${day(plan.objectif.date)} · ${num(plan.objectif.distance_km)} km · ${num(plan.objectif.d_plus_m)} m D+${plan.objectif.nuit ? ' · de nuit' : ''}`"
        />
        <KpiCard
          label="Semaine en cours"
          :value="current ? `S${current.numero}` : '–'"
          :note="current ? cap(current.phase) : 'hors du plan'"
        />
        <KpiCard
          label="Séances cette semaine"
          :value="current ? `${doneCount(current)} / ${current.seances.length}` : '–'"
          :note="current ? `${minutes(current.minutes_faites)} couru sur ${minutes(current.duree_totale_min)} prévu` : ''"
        />
        <KpiCard
          label="Prochain événement"
          :value="nextEvent ? `J-${daysTo(nextEvent.date)}` : '–'"
          :note="nextEvent ? `${nextEvent.nom} · ${day(nextEvent.date)}${nextEvent.date_a_confirmer ? ' (à confirmer)' : ''}` : ''"
        />
      </section>

      <section v-if="data.signals.length" class="signals-card">
        <div class="head">
          <strong>Règles du plan à surveiller</strong>
          <InfoTip label="Règles">
            Valeurs Garmin les plus récentes comparées aux règles d'adaptation du plan. Survoler chaque
            indicateur pour la règle correspondante.
          </InfoTip>
        </div>
        <ul>
          <li v-for="s in data.signals" :key="s.label" :title="s.rule">
            <i :style="{ background: SIGNAL[s.status] }" />
            <span class="muted">{{ s.label }}</span>
            <span>{{ s.value }}</span>
            <span class="muted small">({{ day(s.date) }})</span>
          </li>
        </ul>
      </section>

      <Card title="Volume prévu et couru" subtitle="Temps de course par semaine du plan">
        <ul class="legend">
          <li><i style="background: var(--axis)" />Prévu</li>
          <li><i style="background: var(--s1)" />Couru</li>
        </ul>
        <ChartBox :build="volumeChart" :height="220" label="Temps de course prévu et couru par semaine du plan" />
      </Card>

      <Card
        v-for="w in weeks"
        :key="w.numero"
        :title="`Semaine ${w.numero} · ${cap(w.phase)}`"
        :subtitle="`${day(w.debut)} – ${day(w.fin)} · ${minutes(w.duree_totale_min)} prévu${w.debut <= data.today ? ` · ${minutes(w.minutes_faites)} couru` : ''}`"
        :collapsible="!w.en_cours"
        :open="w.en_cours"
        what="le détail"
        :class="{ current: w.en_cours, past: w.passee }"
      >
        <template #actions>
          <span v-if="w.en_cours" class="badge">En cours</span>
          <span v-else-if="w.passee" class="muted small">{{ doneCount(w) }} / {{ w.seances.length }} séances</span>
        </template>

        <div v-if="w.debut <= data.today" class="progress" :title="`${minutes(w.minutes_faites)} sur ${minutes(w.duree_totale_min)}`">
          <span :style="{ width: `${Math.min(100, (100 * w.minutes_faites) / w.duree_totale_min)}%` }" />
        </div>

        <p v-for="e in eventsIn(w)" :key="e.id" class="event">
          🏁 <strong>{{ e.nom }}</strong> · {{ day(e.date) }}{{ e.date_a_confirmer ? ' (à confirmer)' : '' }} ·
          {{ num(e.distance_km) }} km<template v-if="e.d_plus_m"> · {{ num(e.d_plus_m) }} m D+</template> — {{ e.role }}
        </p>

        <ul class="sessions">
          <li v-for="s in w.seances" :key="s.id">
            <div class="s-head">
              <span class="prio" :title="`Priorité ${s.priorite} (1 = à faire en premier)`">{{ s.priorite }}</span>
              <strong>{{ TYPES[s.type] ?? s.type }}</strong>
              <span v-if="s.duree_min" class="muted">{{ minutes(s.duree_min) }}</span>
              <span v-if="s.d_plus_m" class="muted">· {{ s.d_plus_m[0] === s.d_plus_m[1] ? num(s.d_plus_m[0]) : `${num(s.d_plus_m[0])}-${num(s.d_plus_m[1])}` }} m D+</span>
              <span class="status" :style="{ color: STATUS[s.status].color, borderColor: STATUS[s.status].color }">{{ STATUS[s.status].label }}</span>
            </div>
            <p class="desc">{{ s.description }}</p>
            <p v-if="s.run" class="run">
              ↳ {{ day(s.run.date) }} · {{ s.run.name }} · {{ minutes(s.run.minutes) }} · {{ num(s.run.km, 1) }} km
              <template v-if="s.run.d_plus"> · {{ num(s.run.d_plus) }} m D+</template>
              <template v-if="s.run.avg_hr"> · FC moy. {{ num(s.run.avg_hr) }}</template>
              <template v-if="s.run.easy_pct != null && (s.type.startsWith('ef') || s.type === 'longue')">
                · {{ s.run.easy_pct }} % du temps en zones 1-2
              </template>
            </p>
          </li>
        </ul>

        <p v-if="w.autres_sorties.length" class="muted small">
          Autres sorties : {{ w.autres_sorties.map((r) => `${day(r.date)} (${minutes(r.minutes)})`).join(', ') }}
        </p>
        <p v-if="w.version_minimale" class="muted small">
          Semaine compliquée, version minimale :
          {{ w.version_minimale.map((id) => TYPES[sessionById(w, id)?.type] ?? id).join(' + ') }}
        </p>
        <p v-if="w.option_week_end_choc" class="muted small">Option week-end choc : {{ w.option_week_end_choc.description }}</p>
        <p v-if="w.notes" class="muted small">{{ w.notes }}</p>
      </Card>

      <Card title="Zones, règles et consignes" collapsible what="les règles">
        <div class="two-cols">
          <div>
            <h3>Zones cardiaques du plan</h3>
            <ul class="plain">
              <li v-if="plan.zones_fc?.ef">Endurance (EF) : FC ≤ {{ plan.zones_fc.ef.fc_max }} — {{ plan.zones_fc.ef.description }}</li>
              <li v-if="plan.zones_fc?.seuil">
                Seuil : {{ plan.zones_fc.seuil.allure_plat }} sur le plat, FC cible ≤ {{ plan.zones_fc.seuil.fc_cible_max }},
                limite {{ plan.zones_fc.seuil.fc_limite }}
              </li>
            </ul>
            <h3>Organisation</h3>
            <p class="small">{{ plan.notes }}</p>
          </div>
          <div>
            <h3>Règles</h3>
            <ul class="plain">
              <li v-for="r in plan.regles" :key="r">{{ r }}</li>
            </ul>
          </div>
        </div>
      </Card>
    </template>
  </div>
</template>

<style scoped>
.signals-card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 18px;
  display: flex; flex-direction: column; gap: 8px;
}
.signals-card .head { display: flex; justify-content: space-between; align-items: center; }
.signals-card ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 8px 22px; font-size: 13px; }
.signals-card li { display: inline-flex; align-items: center; gap: 6px; cursor: help; }
.signals-card i { width: 8px; height: 8px; border-radius: 50%; }
.small { font-size: 12px; }
.current { border-color: var(--ink-2); }
.past { opacity: 0.85; }
.badge { font-size: 12px; padding: 2px 8px; border-radius: 999px; background: var(--ink); color: var(--surface); }
.progress { height: 6px; border-radius: 3px; background: var(--grid); overflow: hidden; margin: 2px 0 10px; }
.progress span { display: block; height: 100%; background: var(--s1); }
.event { margin: 4px 0 10px; font-size: 13px; }
.sessions { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.sessions li { border-top: 1px solid var(--grid); padding-top: 8px; }
.s-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 14px; }
.prio {
  width: 20px; height: 20px; border-radius: 50%; display: inline-grid; place-items: center; flex: none;
  font-size: 11px; font-weight: 600; background: var(--grid); color: var(--ink-2); cursor: help;
}
.status { margin-left: auto; font-size: 12px; border: 1px solid; border-radius: 999px; padding: 1px 8px; }
.desc { margin: 4px 0 0 28px; font-size: 13px; color: var(--ink-2); }
.run { margin: 4px 0 0 28px; font-size: 13px; }
.two-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr)); gap: 8px 24px; }
h3 { font-size: 13px; margin: 8px 0 4px; color: var(--ink-2); font-weight: 600; }
.plain { margin: 0; padding-left: 18px; font-size: 13px; display: flex; flex-direction: column; gap: 4px; }
code { font-size: 12px; }
</style>
