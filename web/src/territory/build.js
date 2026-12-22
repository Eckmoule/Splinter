// Prépare tous les tracés pour la carte : points réguliers, nombre de passages, pente, cases explorées.
import { light } from '../lib/motion'
import { localFrame } from '../map/gl'

const STEP = light ? 60 : 30 // mètres entre deux points redessinés
const GRID = 40 // maille de comptage des passages (m)
const FLOATS = 16
const key = (cx, cy) => (cx + 60000) * 131072 + (cy + 60000)
const clamp01 = (v) => Math.max(0, Math.min(1, v))

/** `runs` : [{ line: [[lon, lat, alt, fc]] }] dans l'ordre du temps ; `cells` : { zoom, list: [[x, y, visites, première sortie]] }. */
export function buildTerritory(runs, cells) {
  const home = runs.at(-1).line[0]
  const frame = localFrame(home)

  // --- points réguliers le long de chaque sortie
  const paths = runs.map((r) => {
    const p = r.line.map(([x, y, alt, hr]) => [...frame.xy(x, y), alt ?? 0, hr ?? 0])
    const out = [p[0]]
    for (let i = 1; i < p.length; i++) {
      const [a, b] = [p[i - 1], p[i]]
      const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / STEP))
      for (let k = 1; k <= n; k++) out.push(a.map((v, j) => v + ((b[j] - v) * k) / n))
    }
    return out
  })

  // --- passages : sorties différentes dans chaque maille
  const passages = new Map()
  paths.forEach((path, run) => {
    for (const [x, y] of path) {
      const k = key(Math.floor(x / GRID), Math.floor(y / GRID))
      const list = passages.get(k)
      if (!list) passages.set(k, [run])
      else if (list.at(-1) !== run) list.push(run)
    }
  })
  const count = (cx, cy) => passages.get(key(cx, cy))?.length ?? 0
  /** Nombre de passages autour d'un point, adouci entre mailles voisines. */
  const heat = (x, y) => {
    const [u, v] = [x / GRID - 0.5, y / GRID - 0.5]
    const [cx, cy] = [Math.floor(u), Math.floor(v)]
    const [fx, fy] = [u - cx, v - cy]
    const soft = (count(cx, cy) * (1 - fx) + count(cx + 1, cy) * fx) * (1 - fy) + (count(cx, cy + 1) * (1 - fx) + count(cx + 1, cy + 1) * fx) * fy
    return Math.max(soft, 0.6 * count(Math.floor(x / GRID), Math.floor(y / GRID)))
  }
  let hottest = 1
  for (const list of passages.values()) hottest = Math.max(hottest, list.length)

  // --- sommets : position, voisins (pour l'épaisseur à l'écran), côté, instant, mesures de 0 à 1
  const total = paths.reduce((n, p) => n + p.length, 0)
  const data = new Float32Array(total * 2 * FLOATS)
  const index = new Uint32Array((total - paths.length) * 6)
  let [v, q] = [0, 0]
  paths.forEach((path, run) => {
    const n = path.length
    for (let i = 0; i < n; i++) {
      const [c, a, b] = [path[i], path[Math.max(0, i - 1)], path[Math.min(n - 1, i + 1)]]
      const [s, e] = [path[Math.max(0, i - 2)], path[Math.min(n - 1, i + 2)]]
      const flat = Math.hypot(e[0] - s[0], e[1] - s[1])
      const slope = flat > STEP ? (100 * (e[2] - s[2])) / flat : 0
      const values = [Math.log1p(heat(c[0], c[1])) / Math.log1p(hottest), clamp01(0.5 + slope / 40), clamp01((c[3] - 105) / 75), clamp01(c[2] / 2600)]
      for (let k = 0; k < 2; k++) data.set([c[0], c[1], c[2], a[0], a[1], a[2], b[0], b[1], b[2], k * 2 - 1, run, i / n, ...values], (v + k) * FLOATS)
      if (i < n - 1) { index.set([v, v + 1, v + 2, v + 2, v + 1, v + 3], q); q += 6 }
      v += 2
    }
  })

  // --- cases explorées : emplacement, altitude du sol, sorties qui les ont traversées
  const ground = new Map()
  const seen = new Map()
  const side = frame.tile(0, 0, cells.zoom)[2]
  const [ox, oy] = frame.tile(0, 0, cells.zoom)
  paths.forEach((path, run) => {
    for (const [x, y, alt] of path) {
      const k = `${Math.floor((x - ox) / side)}/${Math.floor((y - oy) / side)}`
      ground.set(k, Math.min(ground.get(k) ?? Infinity, alt))
      const list = seen.get(k)
      if (!list) seen.set(k, [run])
      else if (list.at(-1) !== run) list.push(run)
    }
  })
  const boxes = cells.list.map(([x, y, visits, first]) => {
    const [px, py] = frame.tile(x, y, cells.zoom)
    const k = `${x}/${y}`
    const list = seen.get(k) ?? [first]
    return { x: px + side / 2, y: py + side / 2, z: ground.get(k) ?? 0, visits, runs: list }
  })
  const firsts = cells.list.map((c) => c[3]).sort((a, b) => a - b)

  return {
    frame, data, index, boxes, side, hottest,
    /** Sorties passées à moins d'une maille de ce point. */
    near(lon, lat) {
      const [x, y] = frame.xy(lon, lat)
      const [cx, cy] = [Math.floor(x / GRID), Math.floor(y / GRID)]
      const found = new Set()
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) passages.get(key(cx + i, cy + j))?.forEach((r) => found.add(r))
      return [...found].sort((a, b) => a - b)
    },
    /** Nombre de cases conquises après la sortie d'indice `run` (incluse). */
    conquered(run) {
      let [a, b] = [0, firsts.length]
      while (a < b) { const m = (a + b) >> 1; if (firsts[m] <= run) a = m + 1; else b = m }
      return a
    },
  }
}
