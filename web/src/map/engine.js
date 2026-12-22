// Socle des cartes : MapLibre, relief 3D, réglages communs.
import { AttributionControl, Map as GLMap, setWorkerUrl } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { light } from '../lib/motion'
import './map.css'
import { darkStyle, heatRamp } from './style'

setWorkerUrl(workerUrl) // servi par l'application : la politique de sécurité interdit les scripts d'ailleurs
export const EXAGGERATION = 1.35

/** Carte sombre en relief. `style` : options de darkStyle ; le reste est passé à MapLibre. */
export function createMap(el, { style = {}, terrain = true, ...options } = {}) {
  const map = new GLMap({
    container: el, style: darkStyle(style), attributionControl: false, maxPitch: 80, minZoom: 2, maxZoom: 17.5, dragRotate: true, pitchWithRotate: true, fadeDuration: 200,
    pixelRatio: Math.min(devicePixelRatio, light ? 1.5 : 2), canvasContextAttributes: { antialias: !light, powerPreference: 'high-performance' },
    cooperativeGestures: false, scrollZoom: false, ...options,
  })
  map.addControl(new AttributionControl({ compact: true }), 'bottom-left')
  // repliée d'emblée : la mention reste accessible par son bouton « i »
  map.once('load', () => el.querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show'))
  if (terrain) map.on('style.load', () => map.setTerrain({ source: 'ground', exaggeration: EXAGGERATION }))
  // la molette ne zoome qu'une fois la carte touchée : sinon elle piégerait le défilement de la page
  const arm = () => map.scrollZoom.enable()
  const disarm = () => map.scrollZoom.disable()
  el.addEventListener('pointerdown', arm)
  el.addEventListener('pointerleave', disarm)
  // sans internet, les tracés restent visibles sur fond noir : une phrase dit pourquoi
  const note = Object.assign(document.createElement('p'), { className: 'map-off small', textContent: 'Fond de carte indisponible : pas de connexion internet' })
  let failures = 0
  map.on('error', (e) => { console.debug('carte', e.error?.message ?? e); if (++failures === 4) el.append(note) })
  map.on('sourcedata', (e) => { if (e.tile && ['base', 'ground', 'shade'].includes(e.sourceId)) { failures = 0; note.remove() } })
  return map
}

/**
 * Colore les altitudes entre [bas, haut] (mètres) ; `null` retire la couleur.
 * MapLibre garde l'image du sol en mémoire et ne la redessine que si la liste des couches visibles change :
 * on alterne donc entre deux couches au lieu de modifier celle qui est affichée.
 */
export function colorAltitudes(map, range) {
  const [old, next] = map.getLayoutProperty('heat-a', 'visibility') === 'visible' ? ['heat-a', 'heat-b'] : ['heat-b', 'heat-a']
  map.setLayoutProperty(old, 'visibility', 'none')
  if (!range) { map.setLayoutProperty(next, 'visibility', 'none'); return }
  map.setPaintProperty(next, 'color-relief-color', heatRamp(...range))
  map.setLayoutProperty(next, 'visibility', 'visible')
}
/** Altitudes basse et haute du relief affiché à l'écran (m), ou null s'il n'est pas chargé. */
export function visibleAltitudes(map) {
  const { clientWidth: w, clientHeight: h } = map.getCanvas()
  const seen = []
  for (let i = 1; i < 14; i++) for (let j = 3; j < 10; j++) {
    const z = map.queryTerrainElevation(map.unproject([(w * i) / 14, (h * j) / 10]))
    if (z) seen.push(z / EXAGGERATION)
  }
  if (seen.length < 8) return null
  seen.sort((a, b) => a - b)
  return [seen[Math.floor(seen.length * 0.04)], seen[Math.floor(seen.length * 0.97)]]
}

/** Boîte [ouest, sud, est, nord] d'une liste de points [lon, lat]. */
export function bounds(points) {
  const b = [180, 90, -180, -90]
  for (const [x, y] of points) {
    if (x < b[0]) b[0] = x
    if (y < b[1]) b[1] = y
    if (x > b[2]) b[2] = x
    if (y > b[3]) b[3] = y
  }
  return b
}
/** Diagonale d'une boîte, en mètres. */
export function diagonal([w, s, e, n]) {
  const k = Math.cos((((s + n) / 2) * Math.PI) / 180)
  return Math.hypot((e - w) * k, n - s) * 111320
}
