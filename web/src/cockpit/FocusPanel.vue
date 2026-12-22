<script setup>
// Ce qui mérite de l'attention, du plus au moins important, avec la marche à suivre.
import { ref } from 'vue'
import { num } from '../lib/format'
import HudPanel from '../ui/HudPanel.vue'
import Icon from '../ui/Icon.vue'

defineProps({ focus: Array, strengths: Array })
const open = ref(0)
const ICONS = { regularite: 'refresh', intensite: 'coeur', sommeil: 'lune', rythme: 'temps', hrv: 'zap', stress: 'zap', derive: 'evolution', chaussures: 'pas' }
</script>

<template>
  <HudPanel title="À travailler" :delay="200">
    <p v-if="!focus.length" class="up">Rien à signaler : tous tes indicateurs sont sur la cible.</p>
    <ol>
      <li v-for="(f, i) in focus" :key="f.key" :class="{ on: open === i }">
        <button type="button" :aria-expanded="open === i" @click="open = open === i ? -1 : i">
          <Icon :name="ICONS[f.key] ?? 'cible'" :size="20" />
          <span class="t">{{ f.title }}</span><b class="num">{{ f.value }}</b>
          <i><u :style="{ width: `${f.progress}%` }" /></i>
          <small>cible : {{ f.target }}</small>
        </button>
        <div class="more" :inert="open !== i">
          <div><p class="muted small">{{ f.why }}</p><p class="act small"><Icon name="chevron" :size="14" /> {{ f.action }}</p></div>
        </div>
      </li>
    </ol>
    <div v-if="strengths.length" class="good">
      <span class="eyebrow">Tes atouts</span>
      <p v-for="s in strengths" :key="s.key" class="small"><Icon name="check" :size="15" /><span><b>{{ s.label }}</b> <span class="muted">{{ s.text }} ({{ num(s.value, 1) }} {{ s.unit }})</span></span></p>
    </div>
  </HudPanel>
</template>

<style scoped>
ol { list-style: none; margin: 0 -8px; padding: 0; display: flex; flex-direction: column; gap: 4px; }
li { border-radius: 12px; transition: background 0.25s; }
li.on { background: rgba(126, 203, 255, 0.06); }
button { width: 100%; display: grid; grid-template-columns: 24px 1fr auto; gap: 5px 10px; align-items: center; text-align: left; border: 0; background: none; padding: 10px; border-radius: 12px; }
button:hover { background: rgba(126, 203, 255, 0.07); }
button svg { color: var(--warn); }
.t { font-weight: 500; }
b { font-weight: 500; font-size: 14px; }
i { grid-column: 2 / -1; height: 4px; border-radius: 4px; background: rgba(126, 203, 255, 0.12); overflow: hidden; }
u { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, var(--bad), var(--warn)); box-shadow: 0 0 10px var(--warn); transition: width 1.2s cubic-bezier(0.2, 0.8, 0.2, 1); }
small { grid-column: 2 / -1; color: var(--ink-3); font-size: 12px; }
.more { display: grid; grid-template-rows: 0fr; transition: grid-template-rows 0.35s; }
.more > div { overflow: hidden; display: flex; flex-direction: column; gap: 6px; padding: 0 12px 0 44px; }
.on .more { grid-template-rows: 1fr; }
.on .more > div { padding-bottom: 12px; }
.act { color: var(--ink); }
.act svg { color: var(--accent); vertical-align: -2px; }
.good { margin-top: auto; border-top: 1px solid var(--line); padding-top: 12px; display: flex; flex-direction: column; gap: 6px; }
.good p { display: flex; gap: 8px; }
.good svg { color: var(--ok); flex: none; margin-top: 2px; }
</style>
