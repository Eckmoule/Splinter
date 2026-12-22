// Sorties rejouées en parallèle : où en était chaque sortie au même temps de course.
import { indexAt } from './metrics'

export const GHOST_COLORS = ['#b79bff', '#ffd56a', '#ff8a4a', '#8fb7ff', '#ff6aa2']
export const MAX_GHOSTS = GHOST_COLORS.length

/** Valeur de `ys` au temps `t`, par interpolation (`ts` croissant). */
export function valueAt(ts, ys, t) {
  if (t <= ts[0]) return ys[0]
  const n = ts.length - 1
  if (t >= ts[n]) return ys[n]
  let [a, b] = [0, n]
  while (b - a > 1) {
    const m = (a + b) >> 1
    if (ts[m] <= t) a = m
    else b = m
  }
  return ys[a] + ((ys[b] - ys[a]) * (t - ts[a])) / (ts[b] - ts[a] || 1)
}

/** Valeur d'un tableau du tracé à un indice fractionnaire. */
export function sample(values, i) {
  const a = Math.max(0, Math.floor(i))
  const b = Math.min(values.length - 1, a + 1)
  const [u, v] = [values[a], values[b]]
  return u == null || v == null ? (u ?? v) : u + (v - u) * (i - a)
}

/**
 * Sortie comparée au temps de course `t` (s) : `i` indice sur le tracé affiché (même fraction du parcours),
 * `gap` en mètres (positif : elle est devant), `hr`, `done` si elle est déjà arrivée.
 */
export function ghostAt(ghost, track, t, here) {
  const r = ghost.replay
  const end = r.d.at(-1) || 1
  const total = track.dist.at(-1) || 1
  const scaled = (valueAt(r.t, r.d, t) / end) * total
  return { i: indexAt(track.dist, scaled), gap: scaled - here, hr: Math.round(valueAt(r.t, r.hr, t)) || null, done: t >= r.t.at(-1) }
}
