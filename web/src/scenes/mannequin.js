// Scène du lanceur de renfo : un mannequin en hologramme qui répète l'exercice en boucle, au tempo de la fiche.
// Glisser pour tourner autour (double-clic : vue de départ). Les segments qui travaillent s'allument en orange.
import { MOVES } from './moves.js'
import { BODY, solve } from './rig.js'
import { THREE, circle, createStage, glowSprite } from './stage.js'

const Y = new THREE.Vector3(0, 1, 0)
const D2R = Math.PI / 180
const EASE = { inOut: (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2), out: (t) => 1 - (1 - t) ** 3, in: (t) => t ** 3 }

// [nom, articulation de départ, d'arrivée, rayon au départ, à l'arrivée, (axe dont on relève la capsule)]
const SEGMENTS = [
  ['pelvis', 'hipR', 'hipL', 0.104, 0.104], ['abdomen', 'pelvis', 'spine', 0.1, 0.108], ['chest', 'spine', 'sternum', 0.112, 0.128],
  ['shoulders', 'shoulderR', 'shoulderL', 0.06, 0.06], ['neck', 'chest', 'neck', 0.042, 0.038],
  ['thighL', 'hipL', 'kneeL', 0.079, 0.052], ['thighR', 'hipR', 'kneeR', 0.079, 0.052],
  ['shinL', 'kneeL', 'ankleL', 0.051, 0.034], ['shinR', 'kneeR', 'ankleR', 0.051, 0.034],
  ['footL', 'heelL', 'toeL', 0.036, 0.027, 'footUpL'], ['footR', 'heelR', 'toeR', 0.036, 0.027, 'footUpR'], // semelle au ras du sol
  ['armL', 'shoulderL', 'elbowL', 0.047, 0.037], ['armR', 'shoulderR', 'elbowR', 0.047, 0.037],
  ['foreL', 'elbowL', 'wristL', 0.036, 0.028], ['foreR', 'elbowR', 'wristR', 0.036, 0.028],
  ['handL', 'wristL', 'handL', 0.03, 0.022], ['handR', 'wristR', 'handR', 0.03, 0.022],
]
const GLOW_JOINTS = ['kneeL', 'kneeR', 'elbowL', 'elbowR', 'ankleL', 'ankleR', 'wristL', 'wristR', 'hipL', 'hipR', 'shoulderL', 'shoulderR']

const BODY_VERTEX = `
varying vec3 vN; varying vec3 vV; varying float vY;
void main(){ vec4 wp = modelMatrix * vec4(position, 1.); vY = wp.y; vec4 mv = viewMatrix * wp; vV = -mv.xyz;
  vN = normalize(normalMatrix * normal); gl_Position = projectionMatrix * mv; }`
const BODY_FRAGMENT = `
uniform vec3 uBase; uniform vec3 uRim; uniform vec3 uHot; uniform float uHeat; uniform float uT;
varying vec3 vN; varying vec3 vV; varying float vY;
void main(){
  vec3 n = normalize(vN); vec3 v = normalize(vV);
  float f = 1. - abs(dot(n, v));
  float rim = pow(f, 2.3);
  float key = max(0., dot(n, normalize(vec3(-0.35, 0.75, 0.55))));
  vec3 tint = mix(uRim, uHot, uHeat);
  float scan = 0.5 + 0.5 * sin(vY * 150. - uT * 2.2);
  vec3 c = uBase * (0.5 + 0.75 * key) + tint * (rim * 1.45 + 0.07 + 0.045 * scan) + uHot * uHeat * (0.2 + 0.07 * scan);
  gl_FragColor = vec4(c, 1.);
}`

function bodyMaterial(rim = '#35d7ff', base = '#0d2740') {
  return new THREE.ShaderMaterial({
    uniforms: { uBase: { value: new THREE.Color(base) }, uRim: { value: new THREE.Color(rim) }, uHot: { value: new THREE.Color('#ff8a3d') },
      uHeat: { value: 0 }, uT: { value: 0 } },
    vertexShader: BODY_VERTEX, fragmentShader: BODY_FRAGMENT,
  })
}

/** Capsule effilée de longueur `len` le long de +y, rayons r1 (bas) et r2 (haut). */
function capsule(r1, r2, len) {
  const pts = []
  for (let i = 0; i <= 6; i++) { const a = -Math.PI / 2 + (i / 6) * (Math.PI / 2); pts.push(new THREE.Vector2(r1 * Math.cos(a), r1 * Math.sin(a))) }
  for (let i = 0; i <= 6; i++) { const a = (i / 6) * (Math.PI / 2); pts.push(new THREE.Vector2(r2 * Math.cos(a), len + r2 * Math.sin(a))) }
  return new THREE.LatheGeometry(pts, 22)
}

// --- accessoires : arêtes lumineuses et faces à peine teintées -----------------------------------
const PROP = '#a488ff'
function wire(geometry, color = PROP, faces = 0.07) {
  const g = new THREE.Group()
  g.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry), new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.9 })))
  g.add(new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: faces, depthWrite: false, side: THREE.DoubleSide })))
  return g
}
function box(w, h, d, x, y, z, color, faces) {
  const g = wire(new THREE.BoxGeometry(w, h, d), color, faces)
  g.position.set(x, y, z)
  return g
}
/** Chaise : dossier du côté -z avant rotation ; `yaw` la fait tourner autour de son centre. */
function chair({ seat = 0.45, x = 0, z = -0.53, yaw = 0 }) {
  const g = new THREE.Group()
  const half = 0.2
  g.add(box(0.42, 0.035, 0.42, 0, seat - 0.0175, 0))
  for (const [dx, dz] of [[-half, -half], [half, -half], [-half, half], [half, half]]) g.add(box(0.03, seat - 0.035, 0.03, dx, (seat - 0.035) / 2, dz, PROP, 0.04))
  for (const dx of [-half, half]) g.add(box(0.03, 0.45, 0.03, dx, seat + 0.225, -half, PROP, 0.04))
  g.add(box(0.42, 0.16, 0.025, 0, seat + 0.36, -half))
  g.position.set(x, 0, z)
  g.rotation.y = yaw * D2R
  return g
}
function step({ height = 0.2, x = 0, z = 0.28, depth = 0.36, width = 0.5 }) {
  return box(width, height, depth, x, height / 2, z, PROP, 0.08)
}
function mat({ x = 0, z = 0, length = 2, width = 0.6, yaw = 0 }) {
  const g = wire(new THREE.BoxGeometry(length, 0.008, width), '#35f0b8', 0.05)
  g.position.set(x, 0.004, z)
  g.rotation.y = yaw * D2R
  return g
}
function wall({ x = -0.5, z = 0, length = 1.4, height = 2.1 }) {
  return box(0.02, height, length, x, height / 2, z, PROP, 0.025)
}
const slider = () => wire(new THREE.CylinderGeometry(0.085, 0.085, 0.012, 28), '#35f0b8', 0.3)
/** Élastique : boucle de petits tubes recalculée à chaque image à partir des points donnés par le mouvement. */
function band(color = '#ff6aa2', radius = 0.011) {
  const g = new THREE.Group()
  const geometry = new THREE.CylinderGeometry(radius, radius, 1, 8, 1, true)
  const material = new THREE.MeshBasicMaterial({ color })
  const bits = []
  const dir = new THREE.Vector3()
  g.userData.update = (pts) => {
    while (bits.length < pts.length) { const m = new THREE.Mesh(geometry, material); bits.push(m); g.add(m) }
    pts.forEach((a, i) => {
      const b = pts[(i + 1) % pts.length]
      dir.copy(b).sub(a)
      const len = Math.max(dir.length(), 1e-4)
      bits[i].position.copy(a).addScaledVector(dir, 0.5)
      bits[i].quaternion.setFromUnitVectors(Y, dir.divideScalar(len))
      bits[i].scale.set(1, len + radius, 1)
    })
  }
  return g
}
function kettlebell() {
  const m = bodyMaterial('#ffd56a', '#2a1d08')
  const g = new THREE.Group()
  const bell = new THREE.Mesh(new THREE.SphereGeometry(0.085, 28, 20), m)
  bell.scale.set(1, 0.94, 1)
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.052, 0.012, 10, 32, Math.PI * 1.25), m)
  handle.rotation.z = -Math.PI * 0.125
  handle.position.y = 0.075
  g.add(bell, handle)
  return g
}

/**
 * Crée la scène dans `el`. `onCue(texte)` : consigne de la phase en cours.
 * Renvoie { setMove(id, { loaded }), setSpeed(k), setPlaying(oui), resetView(), dispose() }.
 */
export function mannequinScene(el, { onCue } = {}) {
  const stage = createStage(el, { fov: 30, bloom: [0.62, 0.5, 0.1] })
  const { scene, camera } = stage

  // corps : une capsule par segment, construite à la bonne longueur (les os ne changent pas de taille)
  const rest = solve({ pelvis: [0, 0.96, 0], feet: { L: { at: [0.1, BODY.ankle, 0] }, R: { at: [-0.1, BODY.ankle, 0] } } })
  const body = new THREE.Group()
  const parts = SEGMENTS.map(([name, a, b, r1, r2, lift]) => {
    const material = bodyMaterial()
    const mesh = new THREE.Mesh(capsule(r1, r2, rest[a].distanceTo(rest[b])), material)
    body.add(mesh)
    return { name, a, b, r1, r2, lift, mesh, material }
  })
  const headMat = bodyMaterial()
  const head = new THREE.Mesh(new THREE.SphereGeometry(BODY.head, 28, 20), headMat)
  head.scale.set(0.95, 1.12, 1.02)
  const visor = new THREE.Mesh(capsule(0.014, 0.014, 0.1), new THREE.MeshBasicMaterial({ color: '#9ff3ff' }))
  body.add(head, visor)
  const sparks = GLOW_JOINTS.map((name) => { const s = glowSprite('#35f0b8', 0.07, 0.55); body.add(s); return { name, s } })
  scene.add(body)

  // sol : deux anneaux et un halo
  const floor = new THREE.Group()
  floor.add(circle(0.55, { y: 0.002, width: 1.4, stroke: '#35d7ff', opacity: 0.5 }), circle(0.95, { y: 0.002, width: 1, stroke: '#35d7ff', opacity: 0.22 }))
  const halo = glowSprite('#35d7ff', 1.6, 0.16)
  halo.position.y = 0.01
  floor.add(halo)
  scene.add(floor)

  let move = null
  let props = {}
  let propGroup = new THREE.Group()
  scene.add(propGroup)
  let timeline = []
  let total = 1
  let clock = 0
  let speed = 1
  let playing = true
  let cue = null
  const view = { yaw: 0, pitch: 0, dyaw: 0, dpitch: 0, tyaw: 0, tpitch: 0, target: new THREE.Vector3(), size: [1.5, 1.9] }

  function setMove(id, { loaded = false } = {}) {
    const base = MOVES[id] ?? null
    const extra = loaded ? base?.withLoad : null
    move = extra ? { ...base, props: [...(base.props ?? []), ...extra.props], attach: (j) => ({ ...base.attach?.(j), ...extra.attach(j) }) } : base
    scene.remove(propGroup)
    propGroup.traverse((o) => { o.geometry?.dispose(); o.material?.dispose?.() })
    propGroup = new THREE.Group()
    props = {}
    body.visible = !!move
    if (!move) return
    for (const name of move.props ?? []) {
      const make = {
        chair: () => chair(move.chair ?? {}), step: () => step(move.step ?? {}), mat: () => mat(move.mat ?? {}), wall: () => wall(move.wall ?? {}),
        kettlebell, sliderL: slider, sliderR: slider, band: () => band(),
      }[name]
      if (make) { props[name] = make(); propGroup.add(props[name]) }
    }
    scene.add(propGroup)
    timeline = []
    let t = 0
    let from = move.timeline[0][0]
    for (const [value, duration, ease, text] of move.timeline) {
      timeline.push({ from, to: value, start: t, duration, ease: EASE[ease] ?? ((x) => x), text })
      t += duration
      from = value
    }
    total = t
    clock = 0
    cue = null
    view.yaw = move.view.yaw
    view.pitch = move.view.pitch
    view.dyaw = view.tyaw = view.dpitch = view.tpitch = 0
    view.target.fromArray(move.view.target)
    view.size = move.view.size
    floor.position.set(view.target.x, 0, view.target.z)
    pose(0)
  }

  function valueAt(t) {
    const seg = timeline.find((s) => t < s.start + s.duration) ?? timeline.at(-1)
    const k = seg.duration ? Math.min(1, (t - seg.start) / seg.duration) : 1
    return { seg, v: seg.from + (seg.to - seg.from) * seg.ease(k) }
  }

  const dir = new THREE.Vector3()
  const start = new THREE.Vector3()
  const end = new THREE.Vector3()
  function pose(dt) {
    if (!move) return
    if (playing) clock = (clock + dt * speed) % total
    const { seg, v } = valueAt(clock)
    if (seg.text && seg.text !== cue) { cue = seg.text; onCue?.(cue) }
    const j = solve(move.pose(v, clock))
    for (const p of parts) {
      start.copy(j[p.a])
      end.copy(j[p.b])
      if (p.lift) { start.addScaledVector(j[p.lift], p.r1); end.addScaledVector(j[p.lift], p.r2) }
      dir.copy(end).sub(start)
      p.mesh.position.copy(start)
      p.mesh.quaternion.setFromUnitVectors(Y, dir.normalize())
    }
    head.position.copy(j.head)
    head.quaternion.copy(j.frames.head)
    const h = j.frames.h
    visor.position.copy(j.head).addScaledVector(h.fwd, 0.088).addScaledVector(h.up, 0.012).addScaledVector(h.side, 0.05)
    visor.quaternion.setFromUnitVectors(Y, h.side.clone().negate())
    sparks.forEach(({ name, s }) => s.position.copy(j[name]))
    const heat = (move.heat?.(v) ?? 0.6) * (0.85 + 0.15 * Math.sin(stage.time * 5))
    const hot = new Set(move.hot ?? [])
    parts.forEach((p) => {
      p.material.uniforms.uHeat.value = hot.has(p.name) ? heat : 0
      p.material.uniforms.uT.value = stage.time
    })
    headMat.uniforms.uT.value = stage.time
    const placed = move.attach?.(j) ?? {}
    for (const [name, at] of Object.entries(placed)) {
      if (!props[name]) continue
      if (at.points) { props[name].userData.update(at.points); continue }
      props[name].position.copy(at.at)
      if (at.q) props[name].quaternion.copy(at.q)
    }
  }

  // --- caméra : cadrage qui fait tenir l'exercice, rotation au doigt ou à la souris
  const place = () => {
    view.dyaw += (view.tyaw - view.dyaw) * 0.12
    view.dpitch += (view.tpitch - view.dpitch) * 0.12
    const yaw = (view.yaw + view.dyaw) * D2R
    const pitch = Math.max(-5, Math.min(70, view.pitch + view.dpitch)) * D2R
    const half = Math.tan((camera.fov * D2R) / 2)
    const [w, hgt] = view.size
    const dist = Math.max(hgt / 2 / half, w / 2 / (half * camera.aspect)) * 1.12 + 0.4
    camera.position.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(dist).add(view.target)
    camera.lookAt(view.target)
  }
  let drag = null
  const down = (e) => { drag = [e.clientX, e.clientY]; el.setPointerCapture?.(e.pointerId) }
  const moveDrag = (e) => {
    if (!drag) return
    view.tyaw -= (e.clientX - drag[0]) * 0.35
    if (e.pointerType === 'mouse') view.tpitch += (e.clientY - drag[1]) * 0.25
    drag = [e.clientX, e.clientY]
  }
  const up = () => { drag = null }
  const resetView = () => { view.tyaw = 0; view.tpitch = 0 }
  el.addEventListener('pointerdown', down)
  el.addEventListener('pointermove', moveDrag)
  el.addEventListener('pointerup', up)
  el.addEventListener('pointercancel', up)
  el.addEventListener('dblclick', resetView)

  // horloge propre : le tempo de la fiche reste juste même quand l'écran affiche peu d'images par seconde
  let lastFrame = performance.now()
  stage.onFrame(() => {
    const now = performance.now()
    pose(Math.min(0.25, (now - lastFrame) / 1000))
    lastFrame = now
    place()
  })

  return {
    setMove,
    setSpeed: (k) => { speed = k },
    setPlaying: (on) => { playing = on },
    resetView,
    dispose() {
      el.removeEventListener('pointerdown', down)
      el.removeEventListener('pointermove', moveDrag)
      el.removeEventListener('pointerup', up)
      el.removeEventListener('pointercancel', up)
      el.removeEventListener('dblclick', resetView)
      stage.dispose()
    },
  }
}

