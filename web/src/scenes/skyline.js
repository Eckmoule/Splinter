// « La cité des jours » : un anneau par année, une tour par journée. Hauteur = énergie dépensée.
import { clamp, damp, ease, lerp, tween } from '../lib/motion'
import { THREE, circle, color, createStage, dust, glowMaterial, line } from './stage'

const INNER = 2.5
const GAP = 1.2 // écart entre deux anneaux
const DEPTH = 0.3 // profondeur d'une tour
const TOP = 3.2 // hauteur de la plus grande journée

/**
 * `days` : [{ date, ring (0 = année la plus ancienne), angle (0 à 1 dans l'année), v (0 à 1), run (0 à 1), race }]
 * `rings` : nombre d'années ; `onPick(index | null)`.
 */
export function skylineScene(el, { days, rings, onPick }) {
  const stage = createStage(el, { fov: 34, bloom: [0.26, 0.45, 0.72] })
  const { scene, camera, pointer } = stage
  const city = new THREE.Group()
  scene.add(city)
  const radius = (ring) => INNER + ring * GAP
  const theta = (a) => a * Math.PI * 2 - Math.PI / 2

  // --- tours
  const n = days.length
  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0)
  const g = new THREE.InstancedBufferGeometry()
  g.index = box.index
  g.setAttribute('position', box.attributes.position)
  g.setAttribute('normal', box.attributes.normal)
  g.instanceCount = n
  const attr = (name, fn, size = 1) => g.setAttribute(name, new THREE.InstancedBufferAttribute(Float32Array.from({ length: n * size }, (_, i) => fn(days[i], i)), size))
  attr('aA', (d) => d.angle)
  attr('aR', (d) => radius(d.ring))
  attr('aV', (d) => d.v)
  attr('aRun', (d) => d.run)
  attr('aRace', (d) => (d.race ? 1 : 0))
  attr('aI', (_, i) => i)
  attr('aT', (_, i) => i / n)
  const uniforms = {
    uT: { value: 0 }, uGrow: { value: 0 }, uPick: { value: -9 }, uFocus: { value: -1 },
    uCold: { value: color('#2c4cff') }, uCyan: { value: color('#35d7ff') }, uHot: { value: color('#ff2f7d') }, uWarm: { value: color('#ff9d4a') }, uGold: { value: color('#ffd56a') },
  }
  const towers = new THREE.Mesh(g, new THREE.ShaderMaterial({
    uniforms,
    vertexShader: `attribute float aA, aR, aV, aRun, aRace, aI, aT; uniform float uGrow, uPick, uT; varying float vY, vH, vRun, vRace, vOn, vR; varying vec3 vN, vP;
      void main(){ float k = clamp(uGrow * 1.9 - aT * .9, 0., 1.); k = 1. - pow(1. - k, 4.); float h = max(.015, aV * ${TOP.toFixed(2)} * k);
        float a = aA * 6.2831853 - 1.5707963; vec3 radial = vec3(cos(a), 0., sin(a)), side = vec3(-sin(a), 0., cos(a));
        float w = 6.2831853 * aR / 366. * .76; vec3 p = radial * (aR + position.z * ${DEPTH.toFixed(2)}) + side * position.x * w; p.y = position.y * h;
        vY = position.y; vH = h; vRun = aRun; vRace = aRace; vR = aR; vOn = 1. - step(.5, abs(aI - uPick)); vP = position;
        vN = normalMatrix * normalize(radial * normal.z + side * normal.x + vec3(0., normal.y, 0.)); gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `uniform vec3 uCold, uCyan, uHot, uWarm, uGold; uniform float uT, uFocus; varying float vY, vH, vRun, vRace, vOn, vR; varying vec3 vN, vP;
      void main(){ vec3 n = normalize(vN); float shade = .35 + .65 * max(0., dot(n, normalize(vec3(.35, .8, .55)))); float y = vY * vH;
        vec3 idle = mix(uCold * .34, uCyan * .72, smoothstep(0., .9, y)); vec3 hot = mix(uHot * .42, uWarm * .95, smoothstep(.1, 1.7, y));
        vec3 c = mix(idle, hot, smoothstep(.02, .12, vRun)) * shade; float top = smoothstep(.90, 1., vY);
        float windows = step(.5, fract(y * 7.)) * step(abs(n.y), .5); c *= .74 + .26 * windows;
        c += top * mix(idle, hot, smoothstep(.02, .12, vRun)) * (.4 + vRun * .5); c = mix(c, uGold * (.22 + .66 * vY * vY) * (.8 + .2 * windows) * (.6 + .4 * shade) + top * .25, vRace);
        if (uFocus >= 0. && abs(vR - uFocus) > .2) c *= .20;
        c = mix(c, vec3(1.), vOn * .75); gl_FragColor = vec4(c, 1.); }`,
  }))
  towers.frustumCulled = false
  city.add(towers)

  // --- sol : pistes des anneaux, rayons des mois, pouls central
  for (let i = 0; i <= rings; i++) city.add(circle(INNER - DEPTH / 2 - 0.12 + i * GAP - (i ? GAP - DEPTH - 0.24 : 0), { width: 1, stroke: '#2f8dff', opacity: 0.4 }))
  for (let m = 0; m < 12; m++) {
    const a = theta(m / 12)
    const [r0, r1] = [INNER - 0.6, radius(rings - 1) + 0.75]
    city.add(line([Math.cos(a) * r0, 0, Math.sin(a) * r0, Math.cos(a) * r1, 0, Math.sin(a) * r1], { width: 1, stroke: '#35d7ff', opacity: m === 0 ? 0.8 : 0.22 }))
  }
  const pool = new THREE.Mesh(new THREE.CircleGeometry(INNER - 0.5, 64).rotateX(-Math.PI / 2), glowMaterial({
    uniforms: { uC: { value: color('#4c7dff') } },
    vertex: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragment: 'uniform float uT; uniform vec3 uC; varying vec3 vP; void main(){ float r = length(vP.xz); float w = pow(.5 + .5 * sin(r * 9. - uT * 1.8), 6.); gl_FragColor = vec4(uC, (.05 + .22 * w) * smoothstep(2., .2, r)); }',
  }))
  const motes = dust(180, radius(rings - 1), 3.4, '#6fb4ff', 0.05)
  city.add(pool, motes)

  let distance = 14
  stage.onResize(({ w, h }) => {
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    const out = radius(rings - 1) + 1
    distance = Math.max((out * 0.98) / Math.sin(Math.atan(tan * (w / h))), (out * 0.9) / tan)
    motes.material.uniforms.uPx.value = h * 1.6
  })

  // --- survol : la tour la plus proche du curseur (au sol ou au sommet)
  const turn = { yaw: 0, v: 0 }
  let drag = null
  let moved = 0
  const down = (e) => { drag = e.clientX; moved = 0; el.setPointerCapture?.(e.pointerId) }
  const move = (e) => { if (drag == null) return; turn.v = (e.clientX - drag) * 0.005; turn.yaw += turn.v; moved += Math.abs(e.clientX - drag); drag = e.clientX }
  const up = () => { drag = null }
  el.addEventListener('pointerdown', down)
  el.addEventListener('pointermove', move)
  el.addEventListener('pointerup', up)
  el.addEventListener('pointercancel', up)
  const ray = new THREE.Raycaster()
  const ndc = new THREE.Vector2()
  const inverse = new THREE.Matrix4()
  const local = new THREE.Ray()
  const [a, b, hit] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()]
  let picked = null
  function pick() {
    if (!pointer.inside || drag != null) return null
    ndc.set(pointer.tx, pointer.ty)
    ray.setFromCamera(ndc, camera)
    local.copy(ray.ray).applyMatrix4(inverse.copy(city.matrixWorld).invert())
    let best = null
    let nearest = Infinity
    for (let i = 0; i < n; i++) {
      const d = days[i]
      if (uniforms.uFocus.value >= 0 && Math.abs(radius(d.ring) - uniforms.uFocus.value) > 0.2) continue
      const t = theta(d.angle)
      const r = radius(d.ring)
      a.set(Math.cos(t) * r, 0, Math.sin(t) * r)
      b.set(a.x, Math.max(0.05, d.v * TOP), a.z)
      const gap = Math.sqrt(local.distanceSqToSegment(a, b, hit))
      if (gap > 0.16) continue
      const depth = hit.distanceToSquared(local.origin)
      if (depth < nearest) { nearest = depth; best = i }
    }
    return best
  }

  const labels = []
  stage.onFrame((time, dt) => {
    if (drag == null) { turn.yaw += turn.v; turn.v = damp(turn.v, 0, 3, dt) }
    city.rotation.y = time * 0.035 + turn.yaw
    const pitch = 0.62 + pointer.y * 0.06
    camera.position.set(pointer.x * 0.5, Math.sin(pitch) * distance, Math.cos(pitch) * distance)
    camera.lookAt(0, -0.15, 0)
    camera.updateMatrixWorld()
    city.updateMatrixWorld(true)
    uniforms.uT.value = pool.material.uniforms.uT.value = motes.material.uniforms.uT.value = time
    labels.forEach((l) => {
      l.world.copy(l.local).applyMatrix4(city.matrixWorld)
      l.node.style.opacity = lerp(0.35, 1, clamp((l.world.z / 6 + 1) / 2))
    })
    const now = pick()
    if (now !== picked) {
      picked = now
      uniforms.uPick.value = now ?? -9
      onPick?.(now)
    }
  })

  let stop = () => {}
  return {
    grow(ms = 2400) { stop(); stop = tween(ms, (t) => (uniforms.uGrow.value = t), { easing: ease.inOut }) },
    /** Met une année en avant (null : toutes). */
    focus(ring) { uniforms.uFocus.value = ring == null ? -1 : radius(ring) },
    months(nodes) {
      nodes.forEach((node, m) => {
        const t = theta((m + 0.5) / 12)
        const r = radius(rings - 1) + 0.85
        const l = { node, local: new THREE.Vector3(Math.cos(t) * r, 0, Math.sin(t) * r), world: new THREE.Vector3() }
        labels.push(l)
        stage.label(node, l.world)
      })
    },
    get dragged() { return moved > 6 },
    dispose() {
      stop()
      el.removeEventListener('pointerdown', down)
      el.removeEventListener('pointermove', move)
      el.removeEventListener('pointerup', up)
      el.removeEventListener('pointercancel', up)
      stage.dispose()
    },
  }
}
