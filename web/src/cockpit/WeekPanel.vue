<script setup>
// La semaine en cours, jour par jour, rapportée à ta semaine habituelle.
import { computed } from 'vue'
import { DAYS, num, plural, toDate } from '../lib/format'
import CountUp from '../ui/CountUp.vue'
import HudPanel from '../ui/HudPanel.vue'

const props = defineProps({ week: Object, today: String, lastRun: Object })
const max = computed(() => Math.max(8, ...props.week.days.map((d) => d.km)))
const ratio = computed(() => (props.week.usual.km ? Math.round((100 * props.week.km) / props.week.usual.km) : null))
const letter = (iso) => DAYS[toDate(iso).getDay()].slice(0, 1).toUpperCase()
</script>

<template>
  <HudPanel title="Cette semaine" domain="energie" :delay="160">
    <div class="sum">
      <div><strong><CountUp :value="week.km" :digits="1" /></strong> <span class="muted">km</span></div>
      <p class="small muted">{{ plural(week.runs, 'sortie') }} · {{ num(week.d_plus) }} m D+<br><span v-if="ratio != null" class="faint">{{ ratio }} % de ta semaine habituelle ({{ num(week.usual.km) }} km)</span></p>
    </div>
    <div class="bars">
      <div v-for="(d, i) in week.days" :key="d.date" :class="{ now: d.date === today, off: d.future }" :title="d.km ? `${num(d.km, 1)} km · ${num(d.d_plus)} m D+` : 'Repos'">
        <b class="num">{{ d.km ? num(d.km, 1) : '' }}</b>
        <i :style="{ height: `${d.km ? Math.max(8, (d.km / max) * 78) : 0}%`, animationDelay: `${300 + i * 70}ms` }" />
        <span>{{ letter(d.date) }}</span>
      </div>
    </div>
    <a v-if="lastRun" class="last small" :href="`#/missions/${lastRun.id}`"><span class="faint">Dernière sortie</span><br>{{ lastRun.name }} · {{ num(lastRun.km, 1) }} km · FC {{ lastRun.avg_hr }}</a>
  </HudPanel>
</template>

<style scoped>
.sum { display: flex; align-items: center; gap: 18px; flex-wrap: wrap; }
strong { font-size: 40px; font-weight: 500; line-height: 1; }
.bars { display: grid; grid-template-columns: repeat(7, 1fr); gap: 8px; min-height: 130px; flex: 1; }
.bars > div { display: flex; flex-direction: column; justify-content: flex-end; align-items: center; gap: 6px; border-radius: 10px; background: linear-gradient(0deg, rgba(126, 203, 255, 0.07), transparent); padding-bottom: 4px; }
i { width: 58%; max-width: 34px; border-radius: 7px 7px 3px 3px; background: linear-gradient(180deg, var(--gold), var(--orange) 60%, color-mix(in srgb, var(--orange) 30%, transparent)); box-shadow: 0 0 20px -4px var(--orange); transform-origin: bottom; animation: grow 0.9s cubic-bezier(0.2, 0.8, 0.2, 1) both; }
@keyframes grow { from { transform: scaleY(0); } }
b { font-size: 13px; font-weight: 500; }
.bars span { font-size: 13px; color: var(--ink-3); }
.bars .now > span { color: #03131a; background: var(--orange); border-radius: 6px; padding: 0 7px; font-weight: 600; }
.off { opacity: 0.45; }
.last { text-decoration: none; border-top: 1px solid var(--line); padding-top: 12px; }
.last:hover { color: var(--orange); }
</style>
