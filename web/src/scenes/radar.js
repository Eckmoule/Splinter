// Radar de forme en relief : un cristal dont chaque sommet est un axe, posé sur un cadran de repères.
import { ease, lerp, still, tween } from '../lib/motion'
import { THREE, circle, color, createStage, dust, glowMaterial, glowSprite, line } from './stage'

const R = 3
const PITCH = 0.74 // inclinaison de la caméra
const angle = (i, n) => (i / n) * Math.PI * 2 - Math.PI / 2
/** Rayon relatif d'un score : 1 = 100 (le cercle extérieur). Au-delà, le cristal déborde, de moins en moins vite pour rester dans le cadre. */
const reach = (score) => (score <= 100 ? score / 100 : 1 + 0.22 * (1 - Math.exp(-(score - 100) / 45)))
const height = (score) => 0.12 + reach(score) * 1.05

export function radarScene(el, { count, accent, accent2 }) {
  const stage = createStage(el, { fov: 36, bloom: [0.34, 0.5, 0.35] })
  const { scene, camera } = stage
  const [a, b] = [color(accent), color(accent2)]
  const group = new THREE.Group()
  scene.add(group)

  // --- cadran
  for (let k = 1; k <= 5; k++) group.add(circle((R * k) / 5, { width: k === 5 ? 1.8 : 1, stroke: accent, opacity: k === 5 ? 0.75 : 0.2 }))
  for (let i = 0; i < count; i++) {
    const t = angle(i, count)
    group.add(line([0, 0, 0, Math.cos(t) * R, 0, Math.sin(t) * R], { width: 1, stroke: accent, opacity: 0.22 }))
  }
  const ticks = []
  for (let i = 0; i < 180; i++) {
    const t = (i / 180) * Math.PI * 2
    const [r0, r1] = [R * 1.07, R * (i % 15 === 0 ? 1.16 : i % 5 === 0 ? 1.12 : 1.095)]
    ticks.push(Math.cos(t) * r0, 0, Math.sin(t) * r0, Math.cos(t) * r1, 0, Math.sin(t) * r1)
  }
  const bezel = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(ticks, 3)),
    new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.5 }))
  const arcs = new THREE.Group()
  for (const [from, to, r] of [[0.1, 1.3, 1.21], [2.2, 2.9, 1.21], [3.6, 5.2, 1.21], [1.5, 2.1, 1.26], [5.4, 6.1, 1.26]]) {
    const pts = []
    for (let i = 0; i <= 40; i++) { const t = lerp(from, to, i / 40); pts.push(Math.cos(t) * R * r, 0, Math.sin(t) * R * r) }
    arcs.add(line(pts, { width: 2, stroke: accent2, opacity: 0.55 }))
  }
  group.add(bezel, arcs)

  // --- balayage
  const sweep = new THREE.Mesh(new THREE.CircleGeometry(R, 96).rotateX(-Math.PI / 2), glowMaterial({
    uniforms: { uC: { value: a } },
    vertex: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragment: `uniform float uT; uniform vec3 uC; varying vec3 vP;
      void main(){ float ang = atan(vP.z, vP.x + 1e-4); float d = mod(ang - uT * .7, 6.28318) / 6.28318; float tail = pow(d, 7.);
        gl_FragColor = vec4(uC, tail * .34 * (1. - smoothstep(${(R * 0.55).toFixed(2)}, ${R.toFixed(1)}, length(vP.xz)) * .7)); }`,
  }))
  group.add(sweep)

  // --- cristal
  const N = count
  const top = new THREE.BufferGeometry()
  top.setAttribute('position', new THREE.BufferAttribute(new Float32Array((N + 1) * 3), 3))
  top.setAttribute('edge', new THREE.Float32BufferAttribute([0, ...Array(N).fill(1)], 1))
  top.setIndex(Array.from({ length: N }, (_, i) => [0, i + 1, ((i + 1) % N) + 1]).flat())
  const topMaterial = glowMaterial({
    uniforms: { uA: { value: a }, uB: { value: b } },
    vertex: 'attribute float edge; varying float vE; varying vec3 vP; void main(){ vE = edge; vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragment: `uniform vec3 uA, uB; uniform float uT; varying float vE; varying vec3 vP;
      void main(){ float wave = .5 + .5 * sin(vE * 22. - uT * 2.2); vec3 c = mix(uB, uA, clamp(.5 + vP.x * .22, 0., 1.));
        gl_FragColor = vec4(c, .05 + .13 * vE * vE + .04 * wave); }`,
  })
  group.add(new THREE.Mesh(top, topMaterial))
  const wall = new THREE.BufferGeometry()
  wall.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 2 * 3), 3))
  wall.setAttribute('h', new THREE.Float32BufferAttribute(Array.from({ length: N * 2 }, (_, i) => (i % 2 ? 1 : 0)), 1))
  wall.setIndex(Array.from({ length: N }, (_, i) => { const [p, q] = [i * 2, ((i + 1) % N) * 2]; return [p, q, p + 1, q, q + 1, p + 1] }).flat())
  group.add(new THREE.Mesh(wall, glowMaterial({
    uniforms: { uA: { value: a }, uB: { value: b } },
    vertex: 'attribute float h; varying float vH; varying vec3 vP; void main(){ vH = h; vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragment: `uniform vec3 uA, uB; uniform float uT; varying float vH; varying vec3 vP;
      void main(){ vec3 c = mix(uB, uA, clamp(.5 + vP.x * .22, 0., 1.)); float lines = smoothstep(.92, 1., fract(vP.y * 9. - uT * .25));
        gl_FragColor = vec4(c, pow(max(vH, 0.), 1.4) * .26 + lines * .12 * vH); }`,
  })))
  let edge = null
  const nodes = Array.from({ length: N }, () => { const s = glowSprite('#e8fffb', 0.3, 0.9); group.add(s); return s })
  const stems = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 6), 3)),
    new THREE.LineBasicMaterial({ color: accent2, transparent: true, opacity: 0.55 }))
  group.add(stems)

  // --- noyau et poussière
  const core = glowSprite(accent2, 1.5, 0.4)
  const motes = dust(260, R * 0.95, 2.6, accent2, 0.07)
  group.add(core, motes)
  stage.onResize(({ h }) => (motes.material.uniforms.uPx.value = h * 1.6))

  // --- comparaison : contour posé sur le cadran
  let ghost = null
  let ghostScores = null

  let shown = Array(N).fill(0)
  function shape(scores) {
    shown = scores
    const p = top.attributes.position.array
    const w = wall.attributes.position.array
    const s = stems.geometry.attributes.position.array
    const ring = []
    const mean = scores.reduce((x, y) => x + y, 0) / N
    p.set([0, height(mean) * 0.75, 0], 0)
    scores.forEach((v, i) => {
      const t = angle(i, N)
      const r = R * Math.max(0.03, reach(v))
      const [x, y, z] = [Math.cos(t) * r, height(v), Math.sin(t) * r]
      p.set([x, y, z], (i + 1) * 3)
      w.set([x, 0, z, x, y, z], i * 6)
      s.set([x, 0, z, x, y, z], i * 6)
      nodes[i].position.set(x, y, z)
      ring.push(x, y, z)
    })
    ring.push(...ring.slice(0, 3))
    ;[top, wall, stems.geometry].forEach((g) => { g.attributes.position.needsUpdate = true; g.computeBoundingSphere() })
    if (!edge) { edge = line(ring, { width: 3, stroke: '#d9fff6' }); edge.frustumCulled = false; group.add(edge) }
    else edge.geometry.setPositions(ring)
    core.position.y = height(mean) * 0.6
  }
  shape(shown)

  let stop = () => {}
  function setScores(target, ms = 1500) {
    stop()
    const from = shown.slice()
    stop = tween(ms, (k) => shape(from.map((v, i) => lerp(v, target[i], k))), { easing: ease.outQuart })
  }
  function setGhost(scores, tint) {
    if (ghost) { group.remove(ghost); ghost.geometry.dispose(); ghost.material.dispose(); ghost = null }
    ghostScores = scores
    if (!scores) return
    const ring = scores.flatMap((v, i) => { const t = angle(i, N); const r = R * Math.max(0.03, reach(v)); return [Math.cos(t) * r, 0.03, Math.sin(t) * r] })
    ghost = line([...ring, ...ring.slice(0, 3)], { width: 2.5, stroke: tint, opacity: 0.95, dashed: [0.16, 0.09] })
    group.add(ghost)
  }

  // --- étiquettes autour du cadran
  const anchors = Array.from({ length: N }, () => new THREE.Vector3())
  const labels = (nodesHtml) => nodesHtml.forEach((node, i) => stage.label(node, anchors[i]))

  // recul de la caméra : toutes les étiquettes doivent tenir dans le cadre, en largeur comme en hauteur
  let far = 12
  stage.onResize(({ w, h }) => {
    const reach = R * (w < 700 ? 1.27 : 1.36)
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    const wide = (reach * (w / 2)) / Math.max(60, w / 2 - 62) / (tan * (w / h))
    const tall = (reach * Math.sin(PITCH)) / (tan * (1 - 90 / h)) + reach * Math.cos(PITCH)
    far = Math.max(wide, tall)
    arcs.visible = w >= 700 // sur un cadre étroit, les étiquettes passent dessus
    anchors.forEach((v, i) => v.set(Math.cos(angle(i, N)) * reach, 0.1, Math.sin(angle(i, N)) * reach))
  })
  stage.onFrame((time) => {
    const yaw = Math.sin(time * 0.16) * 0.09 + stage.pointer.x * 0.2
    const pitch = PITCH + stage.pointer.y * 0.07
    camera.position.set(Math.sin(yaw) * Math.cos(pitch) * far, Math.sin(pitch) * far, Math.cos(yaw) * Math.cos(pitch) * far)
    camera.lookAt(0, 0, 0.25)
    ;[sweep, motes, ...group.children.filter((c) => c.material?.uniforms?.uT)].forEach((m) => (m.material.uniforms.uT.value = time))
    bezel.rotation.y = time * 0.03
    arcs.rotation.y = -time * 0.08
    core.scale.setScalar(1.5 + Math.sin(time * 2.1) * 0.14)
    nodes.forEach((s, i) => s.scale.setScalar(0.3 + 0.05 * Math.sin(time * 2.6 + i)))
  })
  return { setScores, setGhost, labels, dispose: () => { stop(); stage.dispose() }, get ghost() { return ghostScores }, still }
}
