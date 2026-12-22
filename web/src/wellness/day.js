// Courbes sur 24 h : réglages des trois mesures et décodage de ce que renvoie l'API.

/** `stops` : couleurs le long de l'échelle ; `gamma` < 1 étire les valeurs basses (nuits) pour qu'elles gardent du relief. */
export const METRICS = {
  hr: {
    label: 'Cœur', icon: 'coeur', unit: 'bpm', lo: 38, hi: 172, gamma: 0.9, color: '#ff6aa2',
    stops: [[0, '#1736a8'], [0.1, '#2b6dff'], [0.2, '#7d4dff'], [0.34, '#ff3f96'], [0.56, '#ff8a3c'], [0.8, '#ffd24a'], [1, '#fff6cf']],
    words: ['Minimum', 'Moyenne', 'Maximum'], note: 'Les vallées sont tes nuits, les pics tes séances.',
  },
  stress: {
    label: 'Stress', icon: 'zap', unit: '', lo: 0, hi: 100, gamma: 1, color: '#ffa04a',
    stops: [[0, '#1748c8'], [0.25, '#2fb4ff'], [0.45, '#ffc04a'], [0.7, '#ff6a3c'], [1, '#ff2e55']],
    words: ['Minimum', 'Moyenne', 'Maximum'], note: "Bleu : ton corps récupère. Orange et rouge : il est sous tension. Pendant l'effort, rien n'est mesuré.",
  },
  bb: {
    label: 'Énergie', icon: 'eclair', unit: '%', lo: 0, hi: 100, gamma: 1, color: '#35f0b8',
    stops: [[0, '#ff2e55'], [0.25, '#ff8a3c'], [0.5, '#4c6dff'], [0.75, '#22c9ee'], [1, '#5cffb0']],
    words: ['Au plus bas', 'Moyenne', 'Au plus haut'], note: 'La nuit recharge ta batterie, la journée et les séances la vident.',
  },
}
export const METRIC_OPTIONS = Object.entries(METRICS).map(([id, m]) => ({ id, label: m.label, icon: m.icon }))
const MISSING = 255

const SHORT_GAP = 4 // quarts d'heure : un trou plus court est comblé, un plus long reste un trou

/** Réponse de /api/paysage -> { dates, bins, raw, present (mesuré), filled (trous interpolés), solid (mesuré ou trou court) }. */
export function decode({ dates, bins, data, waiting }) {
  const raw = Uint8Array.from(atob(data), (c) => c.charCodeAt(0))
  const filled = new Float32Array(raw.length)
  const present = new Uint8Array(raw.length)
  const solid = new Uint8Array(raw.length)
  for (let r = 0; r < dates.length; r++) {
    const at = r * bins
    const known = []
    for (let b = 0; b < bins; b++) if (raw[at + b] !== MISSING) { known.push(b); present[at + b] = 1 }
    if (!known.length) continue
    for (let b = 0, k = 0; b < bins; b++) {
      while (k < known.length - 1 && known[k + 1] <= b) k++
      const [a, z] = [known[k], known[Math.min(known.length - 1, k + 1)]]
      const t = z > a ? Math.max(0, Math.min(1, (b - a) / (z - a))) : 0
      filled[at + b] = raw[at + a] * (1 - t) + raw[at + z] * t
      solid[at + b] = present[at + b] || (b > a && z > b && z - a <= SHORT_GAP + 1) ? 1 : 0
    }
  }
  return { dates, bins, raw, filled, present, solid, waiting }
}

/** Mesures connues d'une journée : { min, mean, max } ou null. */
export function summary(land, row) {
  let [n, sum, min, max] = [0, 0, Infinity, -Infinity]
  for (let i = row * land.bins; i < (row + 1) * land.bins; i++) {
    if (!land.present[i]) continue
    const v = land.raw[i]
    n++
    sum += v
    min = Math.min(min, v)
    max = Math.max(max, v)
  }
  return n ? { min, mean: sum / n, max } : null
}

/** Journée type entre deux lignes : médiane et plage habituelle (une journée sur six de chaque côté), par quart d'heure. */
export function typical(land, from, to) {
  return Array.from({ length: land.bins }, (_, b) => {
    const v = []
    for (let r = from; r < to; r++) if (land.present[r * land.bins + b]) v.push(land.raw[r * land.bins + b])
    if (v.length < 4) return null
    v.sort((x, y) => x - y)
    const q = (p) => v[Math.min(v.length - 1, Math.floor(p * v.length))]
    return { mid: q(0.5), low: q(0.16), high: q(0.84) }
  })
}
