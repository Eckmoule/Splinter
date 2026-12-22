// Navigation par ancre : #/, #/odyssee, #/missions/123...
import { computed, defineAsyncComponent, ref } from 'vue'

const page = (loader) => ({ loader, component: defineAsyncComponent(loader) })

export const PAGES = [
  { name: 'cockpit', path: '', label: 'Cockpit', tagline: 'Ta forme, maintenant', icon: 'cockpit', accent: '#35d7ff', accent2: '#35f0b8', ...page(() => import('../views/Cockpit.vue')) },
  { name: 'plan', path: 'plan', label: 'Plan', tagline: 'Ta saison, séance par séance', icon: 'plan', accent: '#b8f34a', accent2: '#35d7ff', ...page(() => import('../views/Plan.vue')) },
  { name: 'odyssee', path: 'odyssee', label: 'Odyssée', tagline: 'Tout ce que tu as accompli', icon: 'odyssee', accent: '#a488ff', accent2: '#35d7ff', ...page(() => import('../views/Odyssey.vue')) },
  { name: 'evolution', path: 'evolution', label: 'Évolution', tagline: 'Ta progression dans le temps', icon: 'evolution', accent: '#35f0b8', accent2: '#b8f34a', ...page(() => import('../views/Evolution.vue')) },
  { name: 'missions', path: 'missions', label: 'Missions', tagline: 'Tes courses, en relief', icon: 'missions', accent: '#ffa04a', accent2: '#ffd56a', ...page(() => import('../views/Missions.vue')) },
  { name: 'territoire', path: 'territoire', label: 'Territoire', tagline: 'Partout où tu as laissé ta trace', icon: 'territoire', accent: '#ff6a5c', accent2: '#ffc44d', ...page(() => import('../views/Territory.vue')) },
  { name: 'sante', path: 'sante', label: 'Santé', tagline: 'Ton corps, jour et nuit', icon: 'sante', accent: '#ff6aa2', accent2: '#a488ff', ...page(() => import('../views/Wellness.vue')) },
]

const hash = ref(location.hash)
window.addEventListener('hashchange', () => (hash.value = location.hash))

const parts = computed(() => hash.value.replace(/^#\/?/, '').split('/'))
export const current = computed(() => PAGES.find((p) => p.path === parts.value[0]) ?? PAGES[0])
/** Paramètre de la page (#/missions/123 -> « 123 »). */
export const param = computed(() => parts.value[1] || null)
export const go = (path) => { location.hash = `#/${path}` }

/** Charge les autres pages en arrière-plan, une fois la première affichée. */
export function preload() {
  const idle = window.requestIdleCallback ?? ((fn) => setTimeout(fn, 1200))
  idle(() => PAGES.forEach((p) => p.loader()))
}
