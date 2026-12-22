// Scène d'une sortie : carte en relief, mur de lumière, repères, survol filmé du tracé.
import { LngLat, MercatorCoordinate } from 'maplibre-gl'
import { css } from '../lib/colors'
import { clamp, damp, ease, lerp, still, tween } from '../lib/motion'
import { indexAt, scale } from '../missions/metrics'
import { EXAGGERATION, bounds, colorAltitudes, createMap, diagonal } from './engine'
import { createRibbon } from './ribbon'

const GROUND = 'run-line'
const PITCH = 57
const NO_PADDING = { top: 0, bottom: 0, left: 0, right: 0 }
const line = (t) => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: t.lon.map((x, i) => [x, t.lat[i]]) } })

/** Cap (degrés) qui couche le grand axe du tracé dans la largeur de l'écran, sans mettre le nord en bas. */
function bestBearing(t) {
  const k = Math.cos((t.lat[0] * Math.PI) / 180)
  const mx = t.lon.reduce((a, b) => a + b, 0) / t.lon.length
  const my = t.lat.reduce((a, b) => a + b, 0) / t.lat.length
  let [xx, yy, xy] = [0, 0, 0]
  t.lon.forEach((x, i) => { const [a, b] = [(x - mx) * k, t.lat[i] - my]; xx += a * a; yy += b * b; xy += a * b })
  const axis = (0.5 * Math.atan2(2 * xy, xx - yy) * 180) / Math.PI // angle du grand axe, depuis l'est
  return clamp(-axis, -75, 75)
}

export function runScene(el, { padding, onFrame }) {
  const map = createMap(el, { center: [3, 46], zoom: 4.6, pitch: 0 })
  const ribbon = createRibbon()
  const view = { size: 4000, wall: 80, busy: true, touched: 0, rate: 1 }
  let track = null
  let paint = null
  let home = null // cadrage d'ensemble
  let ready = false
  let dead = false
  const stops = { rise: () => {}, mix: () => {}, flight: () => {} }

  map.on('style.load', () => {
    map.addSource(GROUND, { type: 'geojson', lineMetrics: true, data: { type: 'FeatureCollection', features: [] } })
    const under = 'buildings'
    map.addLayer({ id: 'run-halo', type: 'line', source: GROUND, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 8, 14, 26], 'line-blur': ['interpolate', ['linear'], ['zoom'], 9, 7, 14, 24], 'line-opacity': 0.55 } }, under)
    map.addLayer({ id: 'run-core', type: 'line', source: GROUND, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 1.6, 14, 4], 'line-opacity': 0.9 } }, under)
    map.addLayer(ribbon.layer)
    ready = true
    if (track) display()
  })

  /** Pied du mur : altitude du relief affiché là où il est chargé, sinon altitude de la montre recalée. */
  function settle() {
    if (!track || dead) return
    const seen = track.lon.map((x, i) => map.queryTerrainElevation([x, track.lat[i]]))
    const gaps = seen.map((v, i) => (v == null ? null : v / EXAGGERATION - track.alt[i])).filter((v) => v != null).sort((a, b) => a - b)
    if (!gaps.length) return
    const shift = gaps[gaps.length >> 1]
    ribbon.setGround(seen.map((v, i) => (v == null || v === 0 ? track.alt[i] + shift : v / EXAGGERATION)))
  }
  map.on('idle', settle)

  /** Cadrage au plus près : étendue du tracé mesurée dans les axes de l'écran, caméra inclinée comprise. */
  function fit() {
    const pad = padding()
    const { clientWidth, clientHeight } = map.getCanvas()
    const bearing = bestBearing(track)
    const [c, s] = [Math.cos((bearing * Math.PI) / 180), Math.sin((bearing * Math.PI) / 180)]
    let [u0, u1, v0, v1] = [Infinity, -Infinity, Infinity, -Infinity]
    track.lon.forEach((x, i) => {
      const m = MercatorCoordinate.fromLngLat([x, track.lat[i]])
      const [u, v] = [m.x * c + m.y * s, m.y * c - m.x * s]
      u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v)
    })
    const fits = (room, extent) => Math.log2(Math.max(80, room) / (Math.max(extent, 1e-7) * 512))
    const zoom = Math.min(fits(clientWidth - pad.left - pad.right, u1 - u0), fits(clientHeight - pad.top - pad.bottom, (v1 - v0) * Math.cos((PITCH * Math.PI) / 180))) - 0.16
    const [um, vm] = [(u0 + u1) / 2, (v0 + v1) / 2]
    return { center: new MercatorCoordinate(um * c - vm * s, um * s + vm * c).toLngLat(), zoom: Math.min(15.4, zoom), bearing, pitch: PITCH, padding: pad }
  }

  function display() {
    const t = track
    view.size = diagonal(bounds(t.lon.map((x, i) => [x, t.lat[i]])))
    view.wall = clamp(view.size / 32, 45, 620)
    ribbon.state.height = view.wall
    ribbon.state.exag = EXAGGERATION
    ribbon.state.head = -1
    ribbon.setPath({ lon: t.lon, lat: t.lat, ground: t.alt, dist: t.dist })
    tint()
    apply(true)
    home = fit()
    stops.rise()
    ribbon.state.rise = 0
    view.busy = true
    const far = diagonal([map.getCenter().lng, map.getCenter().lat, home.center.lng, home.center.lat]) > 60000
    const arrive = () => { view.busy = false }
    if (still.value) { map.jumpTo(home); arrive() }
    else if (map.getZoom() < 7) { map.jumpTo({ ...home, zoom: home.zoom - 2.2, pitch: 12, bearing: home.bearing - 50 }); map.easeTo({ ...home, duration: 3600, easing: ease.outQuart }); map.once('moveend', arrive) }
    else { map.flyTo({ ...home, duration: far ? 4200 : 2600, curve: 1.3 }); map.once('moveend', arrive) }
    stops.rise = tween(2600, (k) => { ribbon.state.rise = k; map.triggerRepaint() }, { delay: still.value ? 0 : 1100, easing: ease.inOut })
  }

  function apply(instant) {
    paint = scale(track, view.metric ?? 'hr')
    ribbon.setColors(paint.colors, instant)
    const n = track.dist.length
    const total = track.dist[n - 1] || 1
    const stopsOf = []
    let last = -1
    for (let k = 0; k <= 110; k++) {
      const i = Math.round(indexAt(track.dist, (k / 110) * total))
      const p = clamp(track.dist[i] / total)
      if (p > last) { stopsOf.push(p, css(paint.rgb(i))); last = p }
    }
    for (const id of ['run-halo', 'run-core']) map.setPaintProperty(id, 'line-gradient', ['interpolate', ['linear'], ['line-progress'], ...stopsOf])
    map.getSource(GROUND).setData(line(track)) // force aussi le sol à se redessiner avec les nouvelles couleurs
    stops.mix()
    ribbon.state.mix = instant ? 1 : 0
    if (!instant) stops.mix = tween(900, (k) => { ribbon.state.mix = k; map.triggerRepaint() }, { easing: ease.inOut })
  }

  const tint = () => colorAltitudes(map, view.heat ? [Math.min(...track.alt), Math.max(...track.alt)] : null)

  // --- vie de la scène : impulsions lumineuses, lente rotation quand on ne touche à rien
  const touch = () => { view.touched = performance.now() }
  for (const e of ['mousedown', 'touchstart', 'wheel']) map.on(e, touch)
  let visible = true
  const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting))
  io.observe(el)
  let raf = 0
  let before = performance.now()
  const loop = (now) => {
    raf = requestAnimationFrame(loop)
    const dt = Math.min(0.05, (now - before) / 1000)
    before = now
    if (!visible || document.hidden || still.value || !track) return
    ribbon.state.time += dt
    if (!view.busy && !view.flying && now - view.touched > 6000 && !map.isMoving()) map.setBearing(map.getBearing() + dt * 1.1)
    map.triggerRepaint()
  }
  raf = requestAnimationFrame(loop)
  ribbon.onRender(() => onFrame?.())

  // --- survol : la caméra suit le coureur, de haut et de loin, sans à-coups
  function flight(start, { onStep, onEnd }) {
    const t = track
    const total = t.dist.at(-1)
    const near = clamp(view.size / 9, 420, 1500)
    const window = clamp(total / 60, 120, 520)
    const at = (d) => { const i = indexAt(t.dist, clamp(d, 0, total)); const a = Math.floor(i); const b = Math.min(a + 1, t.lon.length - 1); return [lerp(t.lon[a], t.lon[b], i - a), lerp(t.lat[a], t.lat[b], i - a), lerp(t.alt[a], t.alt[b], i - a)] }
    /** Position moyenne autour de `d` : gomme les lacets. */
    const soft = (d, w) => { let [x, y, z] = [0, 0, 0]; for (let k = -4; k <= 4; k++) { const p = at(d + (k / 4) * w); x += p[0]; y += p[1]; z += p[2] } return [x / 9, y / 9, z / 9] }
    const seconds = clamp(16 + total / 1000 * 0.9, 20, 62)
    const speed = total / seconds
    const k = Math.cos((t.lat[0] * Math.PI) / 180)
    const heading = (d) => { const [a, b] = [soft(d - window * 1.4, window), soft(d + window * 2.4, window)]; return Math.atan2((b[0] - a[0]) * k, b[1] - a[1]) }
    let d = start
    let course = heading(d)
    let target = [...soft(d, window)]
    let high = null
    let last = performance.now()
    let id = 0
    view.flying = true
    map.stop()
    map.setCenterClampedToGround(false)
    const wallFrom = ribbon.state.height
    const wallTo = Math.min(view.wall, near * 0.085)
    const entry = { k: 0, from: { center: map.getCenter(), zoom: map.getZoom(), pitch: map.getPitch(), bearing: map.getBearing(), elevation: map.getCenterElevation(), padding: map.getPadding() } }
    const step = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      entry.k = Math.min(1, entry.k + dt / 2.6)
      const e = ease.inOut(entry.k)
      d = Math.min(total, d + speed * view.rate * dt * e)
      const want = heading(d)
      course += Math.atan2(Math.sin(want - course), Math.cos(want - course)) * (1 - Math.exp(-0.75 * dt))
      const goal = soft(d + window * 0.5, window * 0.6)
      target = target.map((v, i) => damp(v, goal[i], 2.2, dt))
      const back = near * 1.5
      const eye = [target[0] - (Math.sin(course) * back) / (111320 * k), target[1] - (Math.cos(course) * back) / 111320]
      const foot = target[2] * EXAGGERATION
      let wanted = Math.max(foot + near * 0.66, (map.queryTerrainElevation(eye) ?? foot) + near * 0.32)
      for (const f of [0.3, 0.55, 0.78]) { // aucune crête entre la caméra et le coureur
        const g = map.queryTerrainElevation([lerp(eye[0], target[0], f), lerp(eye[1], target[1], f)])
        if (g != null) wanted = Math.max(wanted, (g + near * 0.07 - foot * f) / (1 - f))
      }
      wanted = Math.min(wanted, foot + near * 2.4)
      high = high == null ? wanted : damp(high, wanted, 1.5, dt)
      const c = map.calculateCameraOptionsFromTo(new LngLat(...eye), high, new LngLat(target[0], target[1]), target[2] * EXAGGERATION)
      if (entry.k < 1) {
        const f = entry.from
        const turn = ((((c.bearing - f.bearing) % 360) + 540) % 360) - 180
        map.jumpTo({ center: [lerp(f.center.lng, c.center.lng, e), lerp(f.center.lat, c.center.lat, e)], zoom: lerp(f.zoom, c.zoom, e), pitch: lerp(f.pitch, c.pitch, e), bearing: f.bearing + turn * e, elevation: lerp(f.elevation, c.elevation ?? 0, e), padding: Object.fromEntries(Object.entries(NO_PADDING).map(([side]) => [side, f.padding[side] * (1 - e)])) })
      } else map.jumpTo({ ...c, padding: NO_PADDING })
      ribbon.state.height = lerp(wallFrom, wallTo, e)
      ribbon.state.head = d
      onStep(indexAt(t.dist, d))
      if (d >= total) { finish(); onEnd?.() } else id = requestAnimationFrame(step)
    }
    const finish = () => { cancelAnimationFrame(id); view.flying = false; map.setCenterClampedToGround(true); stops.flight = () => {} }
    stops.flight = finish
    id = requestAnimationFrame(step)
  }

  return {
    map, ribbon,
    get paint() { return paint },
    show(run) { stops.flight(); track = run.track; if (ready) display() },
    metric(key) { view.metric = key; if (ready && track) apply(false) },
    heat(on) { view.heat = on; if (ready && track) tint() },
    /** Allume le tracé jusqu'au point i (null : en entier). */
    head(i) { ribbon.state.head = i == null ? -1 : lerp(track.dist[Math.floor(i)], track.dist[Math.min(track.dist.length - 1, Math.floor(i) + 1)], i % 1); map.triggerRepaint() },
    fly(from, hooks) { stops.flight(); flight(from == null ? 0 : lerp(track.dist[Math.floor(from)], track.dist[Math.min(track.dist.length - 1, Math.floor(from) + 1)], from % 1), hooks) },
    /** Vitesse du survol (1 : normale), modifiable pendant la lecture. */
    rate(r) { view.rate = r },
    stop() { stops.flight() },
    /** Retour à la vue d'ensemble. */
    overview() {
      stops.flight()
      if (!home) return
      ribbon.state.head = -1
      const height = ribbon.state.height
      tween(1400, (k) => { ribbon.state.height = lerp(height, view.wall, k); map.triggerRepaint() })
      if (still.value) map.jumpTo(home)
      else map.flyTo({ ...home, duration: 2400, curve: 1.2 })
    },
    /** Approche d'un point du tracé. */
    visit(i) {
      stops.flight()
      touch()
      const a = Math.floor(i)
      ribbon.state.height = Math.min(view.wall, 110)
      const to = { center: [track.lon[a], track.lat[a]], zoom: 14.6, pitch: 66, bearing: map.getBearing() + 35, padding: NO_PADDING }
      if (still.value) map.jumpTo(to)
      else map.flyTo({ ...to, duration: 2600, curve: 1.25 })
    },
    refit() { if (track && ready && !view.flying) { home = fit(); map.jumpTo(home) } },
    dispose() { dead = true; cancelAnimationFrame(raf); io.disconnect(); Object.values(stops).forEach((fn) => fn()); map.remove() },
  }
}
