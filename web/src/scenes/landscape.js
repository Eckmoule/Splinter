// Relief des journées : une ligne par jour, de minuit à minuit. Le passé est au fond, le jour choisi au premier plan ;
// les jours suivants attendent à plat sous le sol.
import { clamp, damp, ease, light, still, tween } from '../lib/motion'
import { THREE, createStage, glowSprite, line } from './stage'

const WIDTH = 24
const HEIGHT = 5
const AHEAD = 6 // distance entre le point visé et le jour choisi, au premier plan

const VERTEX = `
attribute vec2 aValue, aKnown; attribute float aSleep, aRow, aBin;
uniform float uMix, uCursor, uHeight; uniform vec2 uGamma;
varying float vA, vB, vKnown, vSleep, vRow, vBin, vShow; varying vec3 vP;
void main(){
  vShow = smoothstep(1., 0., aRow - uCursor);
  vA = aValue.x; vB = aValue.y; vKnown = mix(aKnown.x, aKnown.y, uMix); vSleep = aSleep; vRow = aRow; vBin = aBin;
  float h = mix(pow(max(aValue.x, 0.), uGamma.x), pow(max(aValue.y, 0.), uGamma.y), uMix) * vKnown; // pas de mesure : pas de relief
  vP = position + vec3(0., h * uHeight * vShow, 0.);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(vP, 1.);
}`
const FRAGMENT = `
uniform sampler2D uRampA, uRampB; uniform float uMix, uCursor, uRows;
varying float vA, vB, vKnown, vSleep, vRow, vBin, vShow; varying vec3 vP;
void main(){
  if (vShow < .02) discard;
  vec3 c = mix(texture2D(uRampA, vec2(vA, .5)).rgb, texture2D(uRampB, vec2(vB, .5)).rgb, uMix);
  float t = mix(vA, vB, uMix);
  vec3 n = normalize(cross(dFdx(vP), dFdy(vP)));
  n *= n.y < 0. ? -1. : 1.;
  float sun = .25 + .75 * max(0., dot(n, normalize(vec3(-.5, .62, .6))));
  // une ligne par jour ; elles se fondent quand elles deviennent plus fines qu'un pixel
  float w = fwidth(vRow), d = abs(fract(vRow + .5) - .5);
  float ridge = (1. - smoothstep(w * .4, w * 1.5, d)) / (1. + 5. * max(0., w - .3));
  // repère toutes les 3 heures
  float hw = fwidth(vBin), hd = abs(fract(vBin / 12. + .5) - .5) * 12.;
  float tick = 1. - smoothstep(hw * .3, hw * 1.3, hd);
  float recent = exp(-max(0., uCursor - vRow) * .35);
  vec3 col = c * (.2 * sun + ridge * (.3 + .95 * t) + .5 * recent * t) + vec3(.05, .16, .24) * tick * .5;
  col = mix(col, vec3(.34, .2, 1.) * dot(col, vec3(.9)), .5 * vSleep);
  col *= mix(.1, 1., vKnown) * mix(.4, 1., smoothstep(0., .55, vRow / max(1., uRows)));
  gl_FragColor = vec4(col * vShow, 1.);
}`

/** Dégradé [[position 0-1, couleur], ...] -> texture. */
function rampTexture(stops) {
  const N = 128
  const data = new Uint16Array(N * 4)
  const list = stops.map(([at, hex]) => [at, new THREE.Color(hex)])
  const c = new THREE.Color()
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1)
    let k = list.findLastIndex(([at]) => at <= t)
    k = clamp(k, 0, list.length - 2)
    c.copy(list[k][1]).lerp(list[k + 1][1], clamp((t - list[k][0]) / (list[k + 1][0] - list[k][0])))
    data.set([c.r, c.g, c.b, 1].map(THREE.DataUtils.toHalfFloat), i * 4)
  }
  const texture = new THREE.DataTexture(data, N, 1, THREE.RGBAFormat, THREE.HalfFloatType)
  texture.magFilter = texture.minFilter = THREE.LinearFilter
  texture.needsUpdate = true
  return texture
}

/** `asleep` : 1 si endormi, pour chaque jour et chaque quart d'heure ; `onHover({ row, bin, x, y } | null)`. */
export function landscapeScene(el, { rows, bins, asleep, onHover }) {
  const total = rows * bins
  const depth = clamp(rows * 0.15, 10, 32)
  const stage = createStage(el, { fov: 32, bloom: [0.42, 0.55, 0.22], far: 200 })
  const { scene, camera, pointer } = stage
  const xOf = (bin) => ((bin + 0.5) / bins - 0.5) * WIDTH
  const zOf = (row) => (rows > 1 ? row / (rows - 1) - 0.5 : 0.5) * depth

  const position = new Float32Array(total * 3)
  const value = new Float32Array(total * 2)
  const known = new Float32Array(total * 2)
  const at = { row: new Float32Array(total), bin: new Float32Array(total) }
  for (let r = 0; r < rows; r++) for (let b = 0; b < bins; b++) {
    const i = r * bins + b
    position.set([xOf(b), 0, zOf(r)], i * 3)
    at.row[i] = r
    at.bin[i] = b
  }
  const index = new Uint32Array(Math.max(0, rows - 1) * (bins - 1) * 6)
  let q = 0
  for (let r = 0; r < rows - 1; r++) for (let b = 0; b < bins - 1; b++) {
    const i = r * bins + b
    index.set([i, i + bins, i + 1, i + 1, i + bins, i + bins + 1], q)
    q += 6
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setIndex(new THREE.BufferAttribute(index, 1))
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3))
  geometry.setAttribute('aValue', new THREE.BufferAttribute(value, 2))
  geometry.setAttribute('aKnown', new THREE.BufferAttribute(known, 2))
  geometry.setAttribute('aSleep', new THREE.BufferAttribute(Float32Array.from(asleep), 1))
  geometry.setAttribute('aRow', new THREE.BufferAttribute(at.row, 1))
  geometry.setAttribute('aBin', new THREE.BufferAttribute(at.bin, 1))
  const blank = rampTexture([[0, '#000000'], [1, '#000000']])
  const uniforms = {
    uRampA: { value: blank }, uRampB: { value: blank }, uMix: { value: 1 }, uGamma: { value: new THREE.Vector2(1, 1) }, uCursor: { value: 0 },
    uRows: { value: rows }, uHeight: { value: HEIGHT },
  }
  const relief = new THREE.Mesh(geometry, new THREE.ShaderMaterial({ uniforms, vertexShader: VERTEX, fragmentShader: FRAGMENT, side: THREE.DoubleSide }))
  relief.frustumCulled = false
  scene.add(relief)

  // --- ligne vive du jour choisi, et rideau de lumière jusqu'au sol
  const start = Array.from({ length: bins }, (_, b) => [xOf(b), 0, 0]).flat()
  const ridge = line(start, { width: light ? 2 : 3, stroke: '#f2fbff' })
  ridge.material.depthTest = false
  ridge.frustumCulled = false
  ridge.renderOrder = 3 // toujours lisible, même derrière un pic
  const veil = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.ShaderMaterial({
    uniforms: { uRampA: uniforms.uRampA, uRampB: uniforms.uRampB, uMix: uniforms.uMix }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    vertexShader: 'attribute vec3 aT; varying vec3 vT; void main(){ vT = aT; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform sampler2D uRampA, uRampB; uniform float uMix; varying vec3 vT; void main(){ vec3 c = mix(texture2D(uRampA, vec2(vT.x, .5)).rgb, texture2D(uRampB, vec2(vT.y, .5)).rgb, uMix); gl_FragColor = vec4(c * (.1 + .5 * vT.z * vT.z), 1.); }',
  }))
  veil.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bins * 6), 3))
  veil.geometry.setAttribute('aT', new THREE.BufferAttribute(new Float32Array(bins * 6), 3))
  veil.geometry.setIndex(Array.from({ length: bins - 1 }, (_, i) => [i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 2, i * 2 + 1, i * 2 + 3]).flat())
  veil.frustumCulled = false
  const spot = glowSprite('#ffffff', 0.7)
  const beam = line([0, 0, 0, 0, 1.5, 0], { width: 1.6, stroke: '#ffffff', opacity: 0.8 })
  spot.material.depthTest = beam.material.depthTest = false
  spot.visible = beam.visible = false
  scene.add(veil, ridge, spot, beam)

  /** Hauteur (0-1) affichée en un point, jour et quart d'heure fractionnaires. */
  function height(row, bin) {
    const [r, b] = [clamp(row, 0, rows - 1), clamp(bin, 0, bins - 1)]
    const [r0, b0] = [Math.floor(r), Math.floor(b)]
    const [r1, b1] = [Math.min(rows - 1, r0 + 1), Math.min(bins - 1, b0 + 1)]
    const mix = uniforms.uMix.value
    const g = uniforms.uGamma.value
    const one = (i) => (Math.pow(value[i * 2], g.x) * (1 - mix) + Math.pow(value[i * 2 + 1], g.y) * mix) * (known[i * 2] * (1 - mix) + known[i * 2 + 1] * mix)
    const along = (k) => one(k * bins + b0) * (1 - (b - b0)) + one(k * bins + b1) * (b - b0)
    return along(r0) * (1 - (r - r0)) + along(r1) * (r - r0)
  }
  function drawRidge(row) {
    const buffer = ridge.geometry.attributes.instanceStart.data
    const [p, t] = [veil.geometry.attributes.position, veil.geometry.attributes.aT]
    const z = zOf(row)
    const i0 = Math.round(row) * bins
    let before = null
    for (let b = 0; b < bins; b++) {
      const point = [xOf(b), height(row, b) * HEIGHT + 0.015, z]
      if (before) buffer.array.set([...before, ...point], (b - 1) * 6)
      before = point
      const [va, vb] = [value[(i0 + b) * 2], value[(i0 + b) * 2 + 1]]
      p.array.set([point[0], 0, z, ...point], b * 6)
      t.array.set([va, vb, 0, va, vb, 1], b * 6)
    }
    buffer.needsUpdate = p.needsUpdate = t.needsUpdate = true
  }

  // --- étiquettes : heures devant, mois sur le côté
  const hours = []
  const months = []

  // --- caméra : suit le jour choisi, se tourne à la souris ou au doigt
  const view = { yaw: -0.2, pitch: 0.47, r: 30, yawTo: -0.2, pitchTo: 0.47 }
  const target = new THREE.Vector3(0, 0.9, 0)
  stage.onResize(({ w, h }) => {
    const wide = w / h > 1.35
    view.r = clamp((WIDTH / 2 + 2) / (Math.tan((camera.fov * Math.PI) / 360) * (w / h)) + AHEAD, 28, 46)
    if (wide) camera.setViewOffset(w, h, -w * 0.035, h * 0.045, w, h)
    else camera.setViewOffset(w, h, 0, -h * 0.07, w, h)
  })
  let grab = null
  const down = (e) => { if (e.button === 0 && !e.target.closest('button, input, a')) grab = { x: e.clientX, y: e.clientY, yaw: view.yawTo, pitch: view.pitchTo } }
  const move = (e) => {
    if (!grab) return
    view.yawTo = clamp(grab.yaw - (e.clientX - grab.x) * 0.004, -1.25, 1.25)
    view.pitchTo = clamp(grab.pitch + (e.clientY - grab.y) * 0.003, 0.14, 1.25)
  }
  const up = () => (grab = null)
  el.addEventListener('pointerdown', down)
  window.addEventListener('pointermove', move)
  window.addEventListener('pointerup', up)
  window.addEventListener('pointercancel', up)

  const ray = new THREE.Raycaster()
  const ndc = new THREE.Vector2()
  const p = new THREE.Vector3()
  /** Premier point du relief touché par le regard sous le curseur. */
  function pick() {
    ndc.set(pointer.tx, pointer.ty)
    ray.setFromCamera(ndc, camera)
    const { origin: o, direction: d } = ray.ray
    if (d.y >= -0.01) return null
    const [from, to] = [(HEIGHT * 1.1 - o.y) / d.y, -o.y / d.y]
    for (let i = 0; i <= 240; i++) {
      p.copy(d).multiplyScalar(from + ((to - from) * i) / 240).add(o)
      const bin = (p.x / WIDTH + 0.5) * bins - 0.5
      const row = (p.z / depth + 0.5) * (rows - 1)
      if (bin < -0.5 || bin > bins - 0.5 || row < -0.5 || row > state.cursor + 0.5) continue
      if (p.y <= height(row, bin) * HEIGHT) return { row: clamp(Math.round(row), 0, rows - 1), bin: clamp(Math.round(bin), 0, bins - 1) }
    }
    return null
  }

  const state = { cursor: 0, hover: null }
  let drawn = ''
  stage.onFrame((time, dt) => {
    view.yaw = damp(view.yaw, view.yawTo, 7, dt || 1)
    view.pitch = damp(view.pitch, view.pitchTo, 7, dt || 1)
    const follow = Math.max(zOf(state.cursor) - AHEAD, -depth / 2)
    target.z = damp(target.z, follow, still.value ? 99 : 4, dt || 1)
    const yaw = view.yaw + pointer.x * 0.07 + Math.sin(time * 0.12) * 0.05
    const pitch = clamp(view.pitch - pointer.y * 0.035, 0.1, 1.3)
    camera.position.set(target.x + Math.sin(yaw) * Math.cos(pitch) * view.r, target.y + Math.sin(pitch) * view.r, target.z + Math.cos(yaw) * Math.cos(pitch) * view.r)
    camera.lookAt(target)

    const was = state.hover
    state.hover = pointer.inside && !grab ? pick() : null
    if (was?.row !== state.hover?.row || was?.bin !== state.hover?.bin) {
      onHover?.(state.hover && { ...state.hover, x: ((pointer.tx + 1) / 2) * stage.size.w, y: ((1 - pointer.ty) / 2) * stage.size.h })
    }
    const row = state.hover?.row ?? state.cursor
    const version = `${row.toFixed(2)} ${uniforms.uMix.value.toFixed(3)} ${generation}`
    if (version !== drawn) { drawRidge(row); drawn = version }
    spot.visible = beam.visible = !!state.hover
    if (state.hover) {
      spot.position.set(xOf(state.hover.bin), height(row, state.hover.bin) * HEIGHT, zOf(row))
      beam.position.copy(spot.position)
    }
    uniforms.uCursor.value = state.cursor
    const front = zOf(state.cursor) + 0.75
    hours.forEach((h) => { h.point.z = front })
    const { w, h } = stage.size
    months.forEach((m) => {
      p.copy(m.point).project(camera)
      const covered = w > 860 && ((p.x + 1) / 2) * w < 400 && ((1 - p.y) / 2) * h < 330 // sous les chiffres du jour
      m.node.style.opacity = m.row <= state.cursor + 0.5 && !covered ? 1 : 0
    })
  })

  let generation = 0
  let stopMix = () => {}
  return {
    /** Change de mesure : valeurs 0-1 et présence, par jour et quart d'heure. */
    setValues({ t, present, stops, gamma }) {
      stopMix()
      const first = generation++ === 0
      for (let i = 0; i < total; i++) {
        value[i * 2] = first ? 0 : value[i * 2 + 1]
        known[i * 2] = first ? present[i] : known[i * 2 + 1]
        value[i * 2 + 1] = t[i]
        known[i * 2 + 1] = present[i]
      }
      geometry.attributes.aValue.needsUpdate = geometry.attributes.aKnown.needsUpdate = true
      const next = rampTexture(stops)
      const old = uniforms.uRampA.value
      uniforms.uRampA.value = first ? next : uniforms.uRampB.value
      uniforms.uRampB.value = next
      if (old !== blank && old !== uniforms.uRampA.value) old.dispose()
      uniforms.uGamma.value.set(first ? gamma : uniforms.uGamma.value.y, gamma)
      uniforms.uMix.value = first ? 1 : 0
      if (!first) stopMix = tween(900, (k) => (uniforms.uMix.value = k), { easing: ease.inOut })
    },
    setCursor(row) { state.cursor = clamp(row, 0, rows - 1) },
    hourLabels(nodes) { nodes.forEach((node, i) => { const point = new THREE.Vector3(xOf((i * bins) / (nodes.length - 1) - 0.5), -0.1, 0); hours.push({ point }); stage.label(node, point) }) },
    monthLabels(list) { list.forEach(({ node, row }) => { const point = new THREE.Vector3(-WIDTH / 2 - 0.9, 0, zOf(row)); months.push({ node, row, point }); stage.label(node, point) }) },
    dispose() {
      stopMix()
      el.removeEventListener('pointerdown', down)
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', up)
      ;[uniforms.uRampA.value, uniforms.uRampB.value, blank].forEach((x) => x.dispose())
      stage.dispose()
    },
  }
}
