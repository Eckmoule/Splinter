<script setup>
// Coquille : fond animé, navigation, en-tête, page courante.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { snapshot } from './lib/api'
import { DAYS, MONTHS_LONG, cap } from './lib/format'
import { still, toggleMotion } from './lib/motion'
import { current, param, preload } from './lib/router'
import Backdrop from './shell/Backdrop.vue'
import NavRail from './shell/NavRail.vue'
import PhoneDialog from './shell/PhoneDialog.vue'
import SyncStatus from './shell/SyncStatus.vue'
import Icon from './ui/Icon.vue'

const now = ref(new Date())
const phone = ref(false)
let timer = 0
onMounted(() => { timer = setInterval(() => (now.value = new Date()), 10000); preload() })
onBeforeUnmount(() => clearInterval(timer))

watch(current, (p) => {
  document.title = `${p.label} · Splinter`
  document.documentElement.style.setProperty('--accent', p.accent)
  document.documentElement.style.setProperty('--accent-2', p.accent2)
}, { immediate: true })
watch(() => current.value.name, () => window.scrollTo({ top: 0 }))
const local = !snapshot && ['localhost', '127.0.0.1'].includes(location.hostname)
</script>

<template>
  <Backdrop />
  <div class="shell">
    <NavRail />
    <div class="main">
      <header class="top">
        <div class="title">
          <h1>{{ current.label }}</h1>
          <p>{{ current.tagline }}</p>
        </div>
        <div class="tools">
          <span class="clock num">{{ cap(DAYS[now.getDay()]) }} {{ now.getDate() }} {{ MONTHS_LONG[now.getMonth()] }} <b>{{ now.getHours() }}:{{ String(now.getMinutes()).padStart(2, '0') }}</b></span>
          <SyncStatus />
          <button v-if="local" type="button" class="btn round" title="Ouvrir sur ton téléphone" aria-label="Ouvrir sur ton téléphone" @click="phone = true"><Icon name="phone" :size="18" /></button>
          <button type="button" class="btn round" :title="still ? 'Activer les animations' : 'Couper les animations'" :aria-label="still ? 'Activer les animations' : 'Couper les animations'" :aria-pressed="!still" :class="{ off: still }" @click="toggleMotion"><Icon name="motion" :size="18" /></button>
        </div>
      </header>
      <main>
        <Transition name="page" mode="out-in"><component :is="current.component" :key="current.name" :param="param" /></Transition>
      </main>
    </div>
  </div>
  <PhoneDialog v-if="phone" @close="phone = false" />
</template>

<style scoped>
.shell { display: grid; grid-template-columns: var(--rail) minmax(0, 1fr); min-height: 100vh; }
.main { min-width: 0; padding: 22px 28px 40px; max-width: 2400px; width: 100%; margin: 0 auto; }
.top { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-bottom: 20px; flex-wrap: wrap; }
h1 { font-size: 34px; font-weight: 500; font-stretch: 118%; line-height: 1.1; letter-spacing: 0.005em; }
.title p { color: var(--accent); font-size: 15px; margin-top: 3px; }
.tools { display: flex; align-items: center; gap: 14px; }
.clock { color: var(--ink-3); font-size: 14px; white-space: nowrap; } .clock b { color: var(--ink); font-weight: 500; margin-left: 6px; }
.off { opacity: 0.5; }
@media (max-width: 1500px) { .shell { --rail: 96px; } }
@media (max-width: 1100px) { .clock { display: none; } }
@media (max-width: 860px) { .shell { grid-template-columns: minmax(0, 1fr); } .main { padding: 16px 14px 96px; } h1 { font-size: 27px; } .top { margin-bottom: 14px; flex-wrap: nowrap; } .tools { gap: 8px; } }
</style>
