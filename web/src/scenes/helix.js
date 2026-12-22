// « ADN de coureur » : une double hélice où chaque sortie est un barreau. Position = date, longueur = km.
import { clamp, damp, ease, lerp, tween } from '../lib/motion'
import { THREE, color, createStage, dust, glowMaterial } from './stage'

const LENGTH = 24 // du premier jour à aujourd'hui
const RADIUS = 1
const TURNS = 10
const TAIL = 0.05 // brins qui se prolongent : la suite reste à écrire
const PER_KM = 0.056
const FLAG = { w: 168, h: 46 } // place réservée à une étiquette de course, en pixels
const FLAG_SMALL = { w: 124, h: 20, top: 168 } // sur téléphone : le nom seul, sous le compteur, les plus longues d'abord
export const TERRAIN = { plat: '#35d7ff', vallonné: '#a488ff', montagne: '#ffa04a' }

const GLSL = `const float TAU = 6.2831853; const float L = ${LENGTH.toFixed(1)}; const float R0 = ${RADIUS.toFixed(2)}; const float TURNS = ${TURNS.toFixed(1)};`

class Strand extends THREE.Curve {
  constructor(phase) { super(); this.phase = phase }
  getPoint(u, target = new THREE.Vector3()) {
    const t = u * (1 + TAIL)
    const a = t * TURNS * Math.PI * 2 + this.phase
    return target.set((t - 0.5) * LENGTH, Math.cos(a) * RADIUS, Math.sin(a) * RADIUS)
  }
}

/** `runs` : [{ id, t (0 à 1), km, terrain, race, name }] ; `onPick(index | null)` ; `onReveal(t)` pendant l'apparition. */
export function helixScene(el, { runs, accent, accent2, onPick, onReveal }) {
  const stage = createStage(el, { fov: 30, bloom: [0.34, 0.42, 0.36] })
  const { scene, camera, pointer } = stage
  const outer = new THREE.Group() // orientation générale
  const spin = new THREE.Group() // rotation de l'hélice sur elle-même
  outer.add(spin)
  scene.add(outer)
  const shared = { uReveal: { value: 0 }, uPick: { value: -9 } }

  // --- brins
  for (const phase of [0, Math.PI]) {
    const strand = new THREE.Mesh(new THREE.TubeGeometry(new Strand(phase), 1500, 0.032, 6), glowMaterial({
      uniforms: { uA: { value: color(accent) }, uB: { value: color(accent2) }, ...shared },
      vertex: 'varying vec2 vUv; varying float vD; void main(){ vUv = uv; vec4 m = modelViewMatrix * vec4(position, 1.); vD = -m.z; gl_Position = projectionMatrix * m; }',
      fragment: `uniform vec3 uA, uB; uniform float uT, uReveal; varying vec2 vUv; varying float vD;
        void main(){ float t = vUv.x * ${(1 + TAIL).toFixed(3)}; float past = 1. - smoothstep(uReveal - .002, uReveal + .004, t);
          float pulse = pow(.5 + .5 * sin(t * 190. - uT * 3.2), 14.); float head = exp(-pow((t - uReveal) * 110., 2.)) * (1. - .75 * smoothstep(.99, 1.02, uReveal));
          vec3 c = mix(uA, uB, clamp(t, 0., 1.));
          gl_FragColor = vec4(c * (1. + pulse * 1.4) + head * vec3(.8, 1., 1.), mix(.10, .62 + .3 * pulse, past) + head); }`,
    }))
    strand.frustumCulled = false
    spin.add(strand)
  }

  // --- barreaux : deux demi-barreaux par sortie, prolongés au-delà des brins selon la distance
  const n = runs.length * 2
  const each = (fn) => Float32Array.from({ length: n }, (_, i) => fn(runs[i >> 1], i & 1, i >> 1))
  const tint = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) color(runs[i >> 1].race ? '#ffe9a8' : TERRAIN[runs[i >> 1].terrain] ?? TERRAIN.plat).toArray(tint, i * 3)
  const attributes = {
    aT: [each((r) => r.t), 1], aLen: [each((r) => r.km * PER_KM), 1], aSide: [each((_, s) => s), 1], aI: [each((_, __, i) => i), 1],
    aRace: [each((r) => (r.race ? 1 : 0)), 1], aColor: [tint, 3],
  }
  const place = `${GLSL} attribute float aT, aLen, aSide, aI, aRace; attribute vec3 aColor; uniform float uReveal, uPick; varying vec3 vC;
    float grown(){ float g = clamp((uReveal - aT) * 26., 0., 1.); return 1. - pow(1. - g, 3.); }
    float turn(){ return aT * TURNS * TAU + aSide * TAU * .5; }`
  const bar = new THREE.CylinderGeometry(1, 1, 1, 6, 1, true).translate(0, 0.5, 0)
  const spikes = new THREE.InstancedBufferGeometry()
  spikes.index = bar.index
  spikes.setAttribute('position', bar.attributes.position)
  spikes.instanceCount = n
  for (const [name, [array, size]] of Object.entries(attributes)) spikes.setAttribute(name, new THREE.InstancedBufferAttribute(array, size))
  const bars = new THREE.Mesh(spikes, glowMaterial({
    uniforms: shared,
    vertex: `${place} varying float vR, vTip, vOn;
      void main(){ float g = grown(), a = turn(); vOn = 1. - step(.5, abs(aI - uPick)); float top = (R0 + aLen) * g; float r = position.y * top;
        float thick = .015 + .016 * aRace + .022 * vOn; vec3 radial = vec3(0., cos(a), sin(a)), side = vec3(0., -sin(a), cos(a));
        vec3 p = vec3((aT - .5) * L + position.x * thick, 0., 0.) + radial * r + side * position.z * thick;
        vR = r; vTip = position.y; vC = aColor; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragment: `varying vec3 vC; varying float vR, vTip, vOn;
      void main(){ float outside = smoothstep(${(RADIUS * 0.98).toFixed(2)}, ${(RADIUS * 1.03).toFixed(2)}, vR); gl_FragColor = vec4(mix(vC, vec3(1.), vOn * .6), mix(.13, .45 + .45 * vTip, outside) + vOn * .5); }`,
  }))
  bars.frustumCulled = false
  spin.add(bars)
  const tips = new THREE.BufferGeometry()
  tips.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3))
  for (const [name, [array, size]] of Object.entries(attributes)) tips.setAttribute(name, new THREE.BufferAttribute(array, size))
  const dots = new THREE.Points(tips, glowMaterial({
    uniforms: { ...shared, uPx: { value: 1 } },
    vertex: `${place} uniform float uPx, uT;
      void main(){ float g = grown(), a = turn(); float on = 1. - step(.5, abs(aI - uPick)); float r = (R0 + aLen) * g;
        vec4 m = modelViewMatrix * vec4((aT - .5) * L, cos(a) * r, sin(a) * r, 1.); gl_Position = projectionMatrix * m;
        float beat = 1. + aRace * .22 * sin(uT * 2.4 + aT * 60.);
        gl_PointSize = g * (.10 + sqrt(aLen) * .13 + aRace * .16 * beat + on * .22) * uPx / -m.z; vC = mix(aColor, vec3(1.), .25 + .5 * on); }`,
    fragment: 'varying vec3 vC; void main(){ float d = length(gl_PointCoord - .5) * 2.; float core = smoothstep(.45, .15, d), halo = pow(max(0., 1. - d), 2.); gl_FragColor = vec4(vC, core + halo * .55); }',
  }))
  dots.frustumCulled = false
  spin.add(dots)

  // --- poussière et repères de temps
  const motes = dust(220, 1, 9, accent, 0.06)
  motes.scale.set(LENGTH / 1.9, 1, 4)
  motes.position.y = -4.5
  outer.add(motes)

  // --- drapeaux des courses : hauteur choisie pour que les étiquettes ne se recouvrent pas
  const races = runs.map((r, i) => ({ ...r, i })).filter((r) => r.race)
  const poles = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(races.length * 6), 3)),
    new THREE.LineBasicMaterial({ color: '#ffd56a', transparent: true, opacity: 0.45 }))
  poles.frustumCulled = false
  outer.add(poles)
  const flags = races.map((r, k) => ({ run: r, k, local: new THREE.Vector3(), world: new THREE.Vector3(), node: null, shown: true }))
  const marks = []
  const probe = new THREE.PerspectiveCamera() // la vue d'ensemble, telle qu'elle sera une fois la caméra posée
  function layoutFlags() {
    const { w, h } = stage.size
    const box = w < 700 ? FLAG_SMALL : FLAG
    const turn = new THREE.Matrix4().makeRotationY(-view.tilt)
    const look = overview(new THREE.Vector3()).applyMatrix4(turn)
    probe.position.set(look.x, 1.6, view.distance)
    probe.lookAt(look)
    probe.updateMatrixWorld()
    const focal = h / (2 * Math.tan((camera.fov * Math.PI) / 360))
    const placed = []
    for (const f of box.top ? [...flags].sort((a, b) => b.run.km - a.run.km) : flags) {
      const x = (f.run.t - 0.5) * LENGTH
      const at = new THREE.Vector3(x, 2.1, 0).applyMatrix4(turn).applyMatrix4(probe.matrixWorldInverse)
      const scale = focal / -at.z
      const spot = { x: w / 2 + at.x * scale, y: h / 2 - at.y * scale }
      let lift = 0
      while (placed.some((p) => Math.abs(p.x - spot.x) < box.w && Math.abs(p.y - spot.y + lift) < box.h)) lift += box.h / 2
      f.shown = !box.top || (spot.y - lift > box.top && spot.x > box.w / 2 && spot.x < w - box.w / 2)
      if (f.shown) placed.push({ x: spot.x, y: spot.y - lift })
      f.local.set(x, 2.1 + lift / scale, 0)
      const top = f.shown ? Math.max(f.local.y - (box.h * 0.44) / scale, Math.min(RADIUS + f.run.km * PER_KM, f.local.y)) : 0
      poles.geometry.attributes.position.array.set([x, 0, 0, x, top, 0], f.k * 6)
    }
    poles.geometry.attributes.position.needsUpdate = true
  }

  // --- caméra : vue d'ensemble, ou voyage le long de l'hélice
  const view = { distance: 20, tilt: 0.2, ride: 0, at: 0 }
  /** Point visé en vue d'ensemble : le milieu, ou plus près du présent quand l'hélice part vers l'horizon. */
  const overview = (out) => out.set(lerp(0, LENGTH * 0.22, clamp((view.tilt - 0.16) / 0.86)), 0.35, 0)
  stage.onResize(({ w, h }) => {
    const aspect = w / h
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    const narrow = clamp((1.9 - aspect) / 1.1)
    view.tilt = lerp(0.16, 1.02, narrow) // cadre étroit : l'hélice part vers l'horizon, le présent devant
    view.distance = Math.max(17.5, ((LENGTH * 0.56 * Math.cos(view.tilt)) / (tan * aspect)) + LENGTH * 0.42 * Math.sin(view.tilt))
    dots.material.uniforms.uPx.value = h / (2 * tan)
    motes.material.uniforms.uPx.value = h * 1.6
    layoutFlags()
  })

  let picked = null
  const m = new THREE.Matrix4()
  const [p, q] = [new THREE.Vector3(), new THREE.Vector3()]
  function pick() {
    if (!pointer.inside || view.ride > 0.01) return null
    const px = ((pointer.tx + 1) / 2) * stage.size.w
    const py = ((1 - pointer.ty) / 2) * stage.size.h
    m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(spin.matrixWorld)
    let best = null
    let near = 22
    for (let i = 0; i < n; i++) {
      const r = runs[i >> 1]
      if (r.t > shared.uReveal.value) continue
      const a = r.t * TURNS * Math.PI * 2 + (i & 1) * Math.PI
      const [x, c, s, end] = [(r.t - 0.5) * LENGTH, Math.cos(a), Math.sin(a), RADIUS + r.km * PER_KM]
      p.set(x, c * 0.5, s * 0.5).applyMatrix4(m)
      q.set(x, c * end, s * end).applyMatrix4(m)
      const [ax, ay, bx, by] = [((p.x + 1) / 2) * stage.size.w, ((1 - p.y) / 2) * stage.size.h, ((q.x + 1) / 2) * stage.size.w, ((1 - q.y) / 2) * stage.size.h]
      const k = clamp(((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2 || 1))
      const d = Math.hypot(px - lerp(ax, bx, k), py - lerp(ay, by, k)) - (q.z < p.z ? 2 : 0)
      if (d < near) { near = d; best = i >> 1 }
    }
    return best
  }

  const eye = new THREE.Vector3(0, 2, 20)
  const aim = new THREE.Vector3()
  const target = new THREE.Vector3()
  stage.onFrame((time, dt) => {
    spin.rotation.x = time * 0.14
    outer.rotation.y = damp(outer.rotation.y, -lerp(view.tilt, 0.35, view.ride) + pointer.x * 0.05 * (1 - view.ride), 4, dt || 1)
    outer.updateMatrixWorld(true)
    // vue d'ensemble
    overview(target).applyMatrix4(outer.matrixWorld)
    const follow = new THREE.Vector3((view.at - 0.5) * LENGTH, 0, 0).applyMatrix4(outer.matrixWorld)
    const wantX = lerp(target.x, follow.x + 1.6, view.ride)
    const want = new THREE.Vector3(wantX, lerp(1.6 + pointer.y * 0.6, 1.9, view.ride), lerp(view.distance, follow.z + 7.2, view.ride))
    const k = dt ? 1 - Math.exp(-5 * dt) : 1
    eye.lerp(want, k)
    aim.lerp(target.lerp(follow, view.ride), k)
    camera.position.copy(eye)
    camera.lookAt(aim)
    camera.updateMatrixWorld()
    for (const c of [...spin.children, motes]) c.material.uniforms.uT.value = time
    const now = shared.uReveal.value
    const latest = flags.findLast((f) => f.run.t <= now && now - f.run.t < 0.1) // en voyage : la dernière course franchie, et elle seule
    flags.forEach((f) => {
      f.world.copy(f.local).setY(lerp(f.local.y, 1.62, view.ride)).applyMatrix4(outer.matrixWorld) // en voyage, l'étiquette descend près des brins
      if (f.node) f.node.style.opacity = (view.ride > 0.5 ? f === latest : f.shown && f.run.t <= now) ? 1 : 0
    })
    marks.forEach((mk) => mk.world.copy(mk.local).applyMatrix4(outer.matrixWorld))
    poles.material.opacity = 0.45 * clamp((shared.uReveal.value - 0.2) * 3) * (1 - view.ride)
    const hit = pick()
    if (hit !== picked) {
      picked = hit
      shared.uPick.value = hit ?? -9
      el.style.cursor = hit == null ? '' : 'pointer'
      onPick?.(hit)
    }
  })

  let stop = () => {}
  const reveal = (t) => { shared.uReveal.value = t; view.at = t; onReveal?.(t) }
  /** Apparition : du premier jour à aujourd'hui. */
  function grow(ms = 2600) {
    stop()
    view.ride = 0
    stop = tween(ms, (t) => reveal(t * 1.02), { easing: ease.inOut, delay: 250 })
  }
  /** Voyage le long de l'hélice ; `onEnd` quand on est revenu au présent. */
  function ride(ms, onEnd) {
    stop()
    reveal(0)
    const halts = [tween(900, (t) => (view.ride = t), { easing: ease.inOut })]
    halts.push(tween(ms, (t) => reveal(t * 1.02), { easing: (t) => t, delay: 500, onEnd: () => {
      halts.push(tween(1800, (t) => (view.ride = 1 - t), { easing: ease.inOut }))
      onEnd?.()
    } }))
    stop = () => halts.forEach((h) => h())
  }
  function skip() { stop(); view.ride = 0; reveal(1.02) }

  return {
    grow, ride, skip,
    /** Étiquettes HTML des courses (même ordre que les sorties marquées `race`). */
    flag(nodes) { nodes.forEach((node, k) => { flags[k].node = node; stage.label(node, flags[k].world) }) },
    /** Étiquettes de dates : [{ node, t }] */
    dates(list) {
      list.forEach(({ node, t }) => {
        const mark = { local: new THREE.Vector3((t - 0.5) * LENGTH, -2.6, 0), world: new THREE.Vector3() }
        marks.push(mark)
        stage.label(node, mark.world)
      })
    },
    get picked() { return picked },
    dispose() { stop(); stage.dispose() },
  }
}
