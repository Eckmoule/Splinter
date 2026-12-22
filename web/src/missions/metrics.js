// Mesures affichables le long d'un tracé : couleur, hauteur du mur, échelle et libellés.
import { HEIGHT, SLOPE, THERMAL, gradient, ramp } from '../lib/colors'
import { num, pace, signed } from '../lib/format'

export const METRICS = {
  hr: { label: 'Cœur', stops: THERMAL, value: (t, i) => t.hr[i], show: (v) => `${num(v)} bpm` },
  // en vitesse : une pause vaut zéro et le plus rapide est le plus chaud
  pace: { label: 'Allure', stops: THERMAL, value: (t, i) => (t.pace[i] ? 1000 / t.pace[i] : null), show: (v) => (v > 0.3 ? `${pace(1000 / v)} /km` : 'arrêt') },
  grade: { label: 'Pente', stops: SLOPE, value: (t, i) => t.grade[i], show: (v) => `${signed(v)} %`, centered: true },
  alt: { label: 'Altitude', stops: HEIGHT, value: (t, i) => t.alt[i], show: (v) => `${num(v)} m` },
}
export const METRIC_OPTIONS = Object.entries(METRICS).map(([id, m]) => ({ id, label: m.label }))

const quantile = (sorted, q) => sorted[Math.min(sorted.length - 1, Math.max(0, Math.round(q * (sorted.length - 1))))]

/** Échelle d'une mesure sur un tracé : { at(i) 0-1, rgb(i), colors (pour le mur), low, high, css }. */
export function scale(track, key) {
  const m = METRICS[key]
  const n = track.t.length
  const values = Array.from({ length: n }, (_, i) => m.value(track, i))
  const known = values.filter((v) => v != null).sort((a, b) => a - b)
  let [low, high] = known.length ? [quantile(known, 0.08), quantile(known, 0.99)] : [0, 1]
  if (key === 'alt') [low, high] = [known[0] ?? 0, known.at(-1) ?? 1]
  if (m.centered) { high = Math.max(6, Math.min(30, Math.max(-low, high))); low = -high }
  if (high - low < 1e-6) high = low + 1
  const color = ramp(m.stops)
  const at = (i) => (values[i] == null ? 0 : Math.max(0, Math.min(1, (values[i] - low) / (high - low))))
  const colors = new Float32Array(n * 4)
  for (let i = 0; i < n; i++) {
    const t = at(i)
    const [r, g, b] = color(t)
    colors.set([r / 255, g / 255, b / 255, m.centered ? 0.3 + 0.7 * Math.abs(t * 2 - 1) : 0.22 + 0.78 * t], i * 4)
  }
  return { at, rgb: (i) => color(at(i)), colors, low: m.show(low), high: m.show(high), css: gradient(m.stops), label: m.label }
}

/** Indice (fractionnaire) du point situé à `d` mètres du départ. */
export function indexAt(dist, d) {
  let [a, b] = [0, dist.length - 1]
  if (d <= dist[0]) return 0
  if (d >= dist[b]) return b
  while (b - a > 1) {
    const m = (a + b) >> 1
    if (dist[m] <= d) a = m
    else b = m
  }
  return a + (d - dist[a]) / (dist[b] - dist[a] || 1)
}
