// Mouvement : animations coupées si le système le demande ou si l'utilisateur les désactive (mémorisé).
import { computed, ref, watchEffect } from 'vue'

const KEY = 'splinter-motion'
const read = () => { try { return localStorage.getItem(KEY) } catch { return null } }
const system = window.matchMedia('(prefers-reduced-motion: reduce)')
const choice = ref(read()) // 'on', 'off' ou null (réglage du système)
const systemReduced = ref(system.matches)
system.addEventListener('change', (e) => (systemReduced.value = e.matches))

/** Vrai si les animations sont coupées. */
export const still = computed(() => (choice.value ? choice.value === 'off' : systemReduced.value))
export function toggleMotion() {
  choice.value = still.value ? 'on' : 'off'
  try { localStorage.setItem(KEY, choice.value) } catch { /* stockage indisponible : valable pour cette page */ }
}
watchEffect(() => document.documentElement.classList.toggle('still', still.value))

/** Petit écran ou appareil tactile : scènes 3D allégées. */
export const light = window.matchMedia('(max-width: 860px), (pointer: coarse)').matches

export const ease = {
  out: (t) => 1 - (1 - t) ** 3,
  outQuart: (t) => 1 - (1 - t) ** 4,
  inOut: (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2),
  back: (t) => 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2,
}
export const lerp = (a, b, t) => a + (b - a) * t
export const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v))
/** Rapproche v de sa cible, indépendamment du nombre d'images par seconde. */
export const damp = (v, target, rate, dt) => lerp(v, target, 1 - Math.exp(-rate * dt))

/** Anime de 0 à 1 ; renvoie une fonction d'arrêt. Sans animation : va directement à 1. */
export function tween(ms, onStep, { easing = ease.out, delay = 0, onEnd } = {}) {
  if (still.value || ms <= 0) {
    onStep(1)
    onEnd?.()
    return () => {}
  }
  let raf = 0
  const start = performance.now() + delay
  const step = (now) => {
    const t = clamp((now - start) / ms)
    if (now >= start) onStep(easing(t))
    if (t < 1) raf = requestAnimationFrame(step)
    else onEnd?.()
  }
  raf = requestAnimationFrame(step)
  return () => cancelAnimationFrame(raf)
}

/** Directive-fonction : appelle `fn` la première fois que l'élément entre à l'écran. */
export function onceVisible(el, fn, threshold = 0.2) {
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) {
      io.disconnect()
      fn()
    }
  }, { threshold })
  io.observe(el)
  return () => io.disconnect()
}
