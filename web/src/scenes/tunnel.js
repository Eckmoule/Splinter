// Le volume de ta forme : un radar par semaine, enfilés le long du temps. Plus le cristal enfle, plus le niveau monte.
import { clamp, damp, lerp } from '../lib/motion'
import { THREE, color, createStage, dust, glowMaterial, glowSprite, line, ramp } from './stage'

const LENGTH = 21
const R = 2.9
const FLOOR = -R - 0.55
// au-delà de 100, le cristal déborde de moins en moins vite (le score lui-même n'a pas de plafond)
const reach = (score) => (score <= 100 ? score / 100 : 1 + 0.22 * (1 - Math.exp(-(score - 100) / 45)))
const radius = (score) => R * (0.08 + 0.92 * reach(score))
export const LEVELS = ['#3a3cff', '#22a7ee', '#35f0b8', '#d8ff5c']

/** `slices` : [{ scores[] }] dans l'ordre du temps ; `races` : positions (0 à 1) à marquer. */
export function tunnelScene(el, { slices, races }) {
  const stage = createStage(el, { fov: 30, bloom: [0.26, 0.4, 0.42] })
  const { scene, camera, pointer } = stage
  const K = slices[0].scores.length
  const N = slices.length
  const body = new THREE.Group()
  scene.add(body)
  const tint = ramp(LEVELS)
  const angle = (k) => (k / K) * Math.PI * 2 + Math.PI / 2
  const at = (i) => (i / (N - 1) - 0.5) * LENGTH
  const uCursor = { value: 0 }

  // --- facettes : chaque semaine est un polygone relié au suivant
  const pos = []
  const col = []
  const index = []
  const c = new THREE.Color()
  slices.forEach((s, i) => {
    for (let k = 0; k <= K; k++) {
      const v = s.scores[k % K]
      const r = radius(v)
      pos.push(at(i), Math.sin(angle(k)) * r, Math.cos(angle(k)) * r)
      tint(v / 100, c).toArray(col, col.length)
      if (i < N - 1 && k < K) {
        const a = i * (K + 1) + k
        index.push(a, a + K + 1, a + 1, a + 1, a + K + 1, a + K + 2)
      }
    }
  })
  const shell = new THREE.BufferGeometry()
  shell.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  shell.setAttribute('tint', new THREE.Float32BufferAttribute(col, 3))
  shell.setIndex(index)
  const dim = `uniform float uCursor; float past(float x){ return mix(1., .16, smoothstep(uCursor, uCursor + .12, x)); } float head(float x){ return exp(-pow((x - uCursor) * 2.2, 2.)); }`
  const skin = new THREE.Mesh(shell, glowMaterial({
    uniforms: { uCursor },
    vertex: 'attribute vec3 tint; varying vec3 vC, vP, vW; void main(){ vC = tint; vW = position; vec4 m = modelViewMatrix * vec4(position, 1.); vP = m.xyz; gl_Position = projectionMatrix * m; }',
    fragment: `${dim} uniform float uT; varying vec3 vC, vP, vW;
      void main(){ vec3 n = normalize(cross(dFdx(vP), dFdy(vP))); float rim = pow(1. - abs(dot(n, normalize(-vP))), 1.6);
        float scan = smoothstep(.97, 1., fract(vW.x * .5 - uT * .12)); float a = (.07 + .34 * rim + .10 * scan) * past(vW.x) + .20 * head(vW.x);
        gl_FragColor = vec4(vC, a); }`,
  }))
  body.add(skin)

  // --- arêtes : une ligne par axe, un anneau par mois
  const edges = []
  const tints = []
  const push = (i, k) => { const o = (i * (K + 1) + k) * 3; edges.push(pos[o], pos[o + 1], pos[o + 2]); tints.push(col[o], col[o + 1], col[o + 2]) }
  for (let k = 0; k < K; k++) for (let i = 0; i < N - 1; i++) { push(i, k); push(i + 1, k) }
  for (let i = 0; i < N; i += 4) for (let k = 0; k < K; k++) { push(i, k); push(i, k + 1) }
  const wire = new THREE.LineSegments(new THREE.BufferGeometry()
    .setAttribute('position', new THREE.Float32BufferAttribute(edges, 3)).setAttribute('tint', new THREE.Float32BufferAttribute(tints, 3)), glowMaterial({
    uniforms: { uCursor },
    vertex: 'attribute vec3 tint; varying vec3 vC; varying float vX; void main(){ vC = tint; vX = position.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragment: `${dim} uniform float uT; varying vec3 vC; varying float vX; void main(){ gl_FragColor = vec4(vC, .62 * past(vX) + .5 * head(vX)); }`,
  }))
  body.add(wire)

  // --- sol gradué et courses
  const grid = []
  for (let i = 0; i < N; i += 4.345) grid.push(at(i), FLOOR, -0.18, at(i), FLOOR, 0.18)
  grid.push(-LENGTH / 2, FLOOR, 0, LENGTH / 2, FLOOR, 0)
  body.add(new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(grid, 3)), new THREE.LineBasicMaterial({ color: '#5fb8d8', transparent: true, opacity: 0.4 })))
  races.forEach((t) => {
    const s = glowSprite('#ffd56a', 0.42, 0.95)
    s.position.set((t - 0.5) * LENGTH, FLOOR, 0)
    body.add(s)
  })
  const motes = dust(200, 1, 7, '#35f0b8', 0.05)
  motes.scale.set(LENGTH / 1.9, 1, 4)
  motes.position.y = -3.5
  body.add(motes)

  // --- curseur : le radar de la semaine choisie
  const ring = line(Array(3 * (K + 1)).fill(0), { width: 3.4, stroke: '#f2ffe0' })
  ring.frustumCulled = false
  const face = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array((K + 1) * 3), 3)),
    new THREE.MeshBasicMaterial({ color: '#8dffcf', transparent: true, opacity: 0.16, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }))
  face.geometry.setIndex(Array.from({ length: K }, (_, k) => [0, k + 1, ((k + 1) % K) + 1]).flat())
  face.frustumCulled = false
  const knots = Array.from({ length: K }, () => { const s = glowSprite('#eaffd0', 0.34, 0.95); body.add(s); return s })
  const drop = line([0, 0, 0, 0, FLOOR, 0], { width: 1.5, stroke: '#eaffd0', opacity: 0.5 })
  drop.frustumCulled = false
  body.add(ring, face, drop)
  const anchors = Array.from({ length: K }, () => ({ local: new THREE.Vector3(), world: new THREE.Vector3() }))
  const marks = []
  let cursor = N - 1

  function setCursor(f) {
    cursor = clamp(f, 0, N - 1)
    const i = Math.min(N - 2, Math.floor(cursor))
    const k1 = cursor - i
    const x = at(cursor)
    const pts = []
    const tri = face.geometry.attributes.position.array
    tri.set([x, 0, 0], 0)
    for (let k = 0; k < K; k++) {
      const r = radius(lerp(slices[i].scores[k], slices[i + 1].scores[k], k1))
      const [y, z] = [Math.sin(angle(k)) * r, Math.cos(angle(k)) * r]
      pts.push(x, y, z)
      tri.set([x, y, z], (k + 1) * 3)
      knots[k].position.set(x, y, z)
      anchors[k].local.set(x, Math.sin(angle(k)) * (R + 0.42), Math.cos(angle(k)) * (R + 0.42))
    }
    pts.push(...pts.slice(0, 3))
    ring.geometry.setPositions(pts)
    face.geometry.attributes.position.needsUpdate = true
    drop.geometry.setPositions([x, 0, 0, x, FLOOR, 0])
    uCursor.value = x
  }
  setCursor(cursor)

  // --- caméra
  const view = { yaw: 0.62, turn: 0.4, distance: 24 }
  stage.onResize(({ w, h }) => {
    const aspect = w / h
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    const narrow = clamp((2 - aspect) / 1.2)
    view.yaw = lerp(0.52, 1.0, narrow)
    view.turn = lerp(0.42, 0.22, narrow)
    view.distance = Math.max(19, (LENGTH * 0.5 * Math.cos(view.yaw)) / (tan * aspect) + LENGTH * 0.4 * Math.sin(view.yaw)) + lerp(1.2, 3, narrow)
    if (w > 760) camera.setViewOffset(w, h, Math.min(150, w * 0.09), 0, w, h) // le panneau de droite ne cache pas le présent
    else camera.clearViewOffset()
    motes.material.uniforms.uPx.value = h * 1.6
  })
  const follow = { x: at(N - 1), turn: 1 }
  const p = new THREE.Vector3()
  stage.onFrame((time, dt) => {
    // plus on approche d'aujourd'hui, plus le radar se présente de face
    follow.turn = damp(follow.turn, cursor / (N - 1), 3, dt || 1)
    body.rotation.y = -view.yaw - view.turn * follow.turn ** 2 + Math.sin(time * 0.13) * 0.05 + pointer.x * 0.14
    body.updateMatrixWorld(true)
    follow.x = damp(follow.x, uCursor.value, 3, dt || 1)
    p.set(follow.x * 0.34, 0, 0).applyMatrix4(body.matrixWorld)
    const near = follow.turn ** 2
    camera.position.set(p.x * 0.8 + 0.6, 3.2 + pointer.y * 0.8, view.distance + 2.4 * near)
    camera.lookAt(p.x + 0.3, -0.5 - 0.75 * near, p.z * 0.4)
    camera.updateMatrixWorld()
    for (const o of [skin, wire, motes]) o.material.uniforms.uT.value = time
    anchors.forEach((a) => a.world.copy(a.local).applyMatrix4(body.matrixWorld))
    marks.forEach((m) => m.world.copy(m.local).applyMatrix4(body.matrixWorld))
    knots.forEach((s, k) => s.scale.setScalar(0.32 + 0.05 * Math.sin(time * 2.6 + k)))
  })

  return {
    setCursor,
    axes(nodes) { nodes.forEach((node, k) => stage.label(node, anchors[k].world)) },
    dates(list) {
      list.forEach(({ node, t }) => {
        const m = { local: new THREE.Vector3((t - 0.5) * LENGTH, FLOOR - 0.45, 0.2), world: new THREE.Vector3() }
        marks.push(m)
        stage.label(node, m.world)
      })
    },
    dispose: () => stage.dispose(),
  }
}
