// « La pizzeria » : une pile de pizzas par mois (une rangée par année), chaque pizza vaut 900 kcal brûlées.
import { damp, ease, tween } from '../lib/motion'
import { THREE, circle, createStage, dust } from './stage'

const COL = 1.08 // écart entre deux mois
const ROW = 1.9 // écart entre deux années
const RADIUS = 0.44 // rayon d'une pizza
const THICK = 0.075 // épaisseur d'une pizza
const STEP = 0.094 // hauteur d'une pizza dans la pile

/** `months` : [{ month: 'AAAA-MM', pizzas }] ; `onPick(index | null)` au survol d'une pile. */
export function pizzaScene(el, { months, onPick }) {
  const stage = createStage(el, { fov: 30, bloom: [0.2, 0.4, 0.78] })
  const { scene, camera, pointer } = stage
  const shop = new THREE.Group()
  scene.add(shop)

  const years = [...new Set(months.map((m) => +m.month.slice(0, 4)))].sort()
  const rows = years.length
  const spot = (m) => {
    const col = +m.month.slice(5, 7) - 1
    const row = years.indexOf(+m.month.slice(0, 4))
    return [(col - 5.5) * COL, (row - (rows - 1) / 2) * ROW] // la plus récente devant
  }

  // --- pizzas : une instance par pizza, la dernière de chaque pile entamée selon la fraction
  const items = []
  months.forEach((m, mi) => {
    const [x, z] = spot(m)
    const full = Math.floor(m.pizzas)
    const part = m.pizzas - full
    const count = full + (part > 0.05 ? 1 : 0)
    for (let k = 0; k < count; k++) items.push({ x, z, level: k, frac: k < full ? 1 : part, month: mi, seed: Math.random(), order: mi / months.length })
  })
  const n = items.length
  const base = new THREE.CylinderGeometry(1, 1, 1, 56, 1, false)
  const g = new THREE.InstancedBufferGeometry()
  g.index = base.index
  g.setAttribute('position', base.attributes.position)
  g.setAttribute('normal', base.attributes.normal)
  g.instanceCount = n
  const attr = (name, fn) => g.setAttribute(name, new THREE.InstancedBufferAttribute(Float32Array.from(items, fn), 1))
  attr('aX', (p) => p.x)
  attr('aZ', (p) => p.z)
  attr('aLevel', (p) => p.level)
  attr('aFrac', (p) => p.frac)
  attr('aMonth', (p) => p.month)
  attr('aSeed', (p) => p.seed)
  attr('aOrder', (p) => p.order)
  const uniforms = { uGrow: { value: 0 }, uPick: { value: -9 } }
  const pizzas = new THREE.Mesh(g, new THREE.ShaderMaterial({
    uniforms,
    side: THREE.DoubleSide,
    vertexShader: `attribute float aX, aZ, aLevel, aFrac, aMonth, aSeed, aOrder; uniform float uGrow, uPick;
      varying vec3 vP, vN; varying float vFrac, vSeed, vOn;
      void main(){
        float k = clamp(uGrow * 2.2 - aOrder * 1.0 - aLevel * .012, 0., 1.); float drop = pow(1. - k, 2.) * 5.;
        float a = aSeed * 6.2831853; mat2 r = mat2(cos(a), -sin(a), sin(a), cos(a));
        vec3 p = position; p.xz = r * (p.xz * ${RADIUS.toFixed(3)}); p.y *= ${THICK.toFixed(3)};
        vec2 jitter = (vec2(fract(aSeed * 13.7), fract(aSeed * 71.3)) - .5) * .06;
        p += vec3(aX + jitter.x, ${(THICK / 2).toFixed(3)} + aLevel * ${STEP.toFixed(3)} + drop, aZ + jitter.y);
        p *= step(.001, k);
        vP = position; vN = normal; vFrac = aFrac; vSeed = aSeed; vOn = 1. - step(.5, abs(aMonth - uPick));
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `varying vec3 vP, vN; varying float vFrac, vSeed, vOn;
      float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      void main(){
        float ang = fract(atan(vP.z, vP.x) / 6.2831853 + .5);
        if (ang > vFrac) discard;
        float r = length(vP.xz);
        vec3 crust = vec3(.86, .50, .20), cheese = vec3(1., .76, .28), sauce = vec3(.92, .26, .12), pep = vec3(.62, .07, .09);
        vec3 c;
        if (vN.y > .5) {
          vec2 q = vP.xz * 3.1 + vSeed * 17.; vec2 cell = floor(q); vec2 f = fract(q) - .5 - (vec2(hash(cell), hash(cell + 3.1)) - .5) * .4;
          float dot1 = step(length(f), .27) * step(hash(cell + 7.) , .6) * step(r, .74);
          float blot = smoothstep(.45, .75, hash(floor(vP.xz * 7. + vSeed * 9.)));
          c = mix(cheese, sauce, blot * .7);
          c = mix(c, pep, dot1);
          c = mix(c, crust * 1.05, smoothstep(.80, .86, r));
          c *= .82 + .18 * smoothstep(1., .6, r);
        } else if (vN.y < -.5) { c = crust * .55; }
        else { c = crust * (.62 + .25 * smoothstep(-.5, .5, vP.y)); }
        vec3 n = normalize(vN); float shade = .5 + .5 * max(0., dot(n, normalize(vec3(.3, .9, .5))));
        c *= shade;
        c = mix(c, c * 1.35 + .08, vOn);
        gl_FragColor = vec4(c, 1.); }`,
  }))
  pizzas.frustumCulled = false
  shop.add(pizzas)

  // --- assiettes : un anneau au sol par mois (vide ou non), une ligne par année
  const plates = new Set(months.map((m) => spot(m).join()))
  years.forEach((y, row) => {
    for (let col = 0; col < 12; col++) {
      const [x, z] = [(col - 5.5) * COL, (row - (rows - 1) / 2) * ROW]
      const ring = circle(RADIUS * 1.12, { width: 1.2, stroke: '#ffb05a', opacity: plates.has(`${x},${z}`) ? 0.55 : 0.14, segments: 48 })
      ring.position.set(x, 0, z)
      shop.add(ring)
    }
  })
  const motes = dust(120, 7, 3.2, '#ffb76a', 0.05)
  shop.add(motes)

  // --- cadrage : toute la grille dans le champ, en largeur comme en hauteur
  const tallest = Math.max(...months.map((m) => Math.ceil(m.pizzas))) * STEP
  let distance = 16
  const PITCH = 0.8
  stage.onResize(({ w, h }) => {
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    const halfW = 6 * COL + 1.1 // avec les années à gauche
    const halfH = ((rows - 1) * ROW) / 2 * Math.sin(PITCH) + tallest * Math.cos(PITCH) * 0.6 + 0.8
    distance = Math.max(halfW / (tan * (w / h)) + ((rows - 1) * ROW) / 2, halfH / tan + 2)
    motes.material.uniforms.uPx.value = h * 1.6
  })

  // --- survol : la pile la plus proche du rayon
  const ray = new THREE.Raycaster()
  const ndc = new THREE.Vector2()
  const inverse = new THREE.Matrix4()
  const local = new THREE.Ray()
  const [a, b, hit] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()]
  function pick() {
    if (!pointer.inside) return null
    ndc.set(pointer.tx, pointer.ty)
    ray.setFromCamera(ndc, camera)
    local.copy(ray.ray).applyMatrix4(inverse.copy(shop.matrixWorld).invert())
    let best = null
    let nearest = Infinity
    months.forEach((m, i) => {
      const [x, z] = spot(m)
      a.set(x, 0, z)
      b.set(x, Math.max(0.1, Math.ceil(m.pizzas) * STEP), z)
      if (Math.sqrt(local.distanceSqToSegment(a, b, hit)) > RADIUS) return
      const depth = hit.distanceToSquared(local.origin)
      if (depth < nearest) { nearest = depth; best = i }
    })
    return best
  }

  const labels = []
  let picked = null
  let yaw = 0
  stage.onFrame((time, dt) => {
    yaw = damp(yaw, pointer.x * 0.18, 3, dt)
    shop.rotation.y = Math.sin(time * 0.18) * 0.05 + yaw
    const pitch = PITCH + pointer.y * 0.05
    camera.position.set(0, Math.sin(pitch) * distance + tallest * 0.3, Math.cos(pitch) * distance)
    camera.lookAt(0, tallest * 0.32, 0)
    camera.updateMatrixWorld()
    shop.updateMatrixWorld(true)
    motes.material.uniforms.uT.value = time
    labels.forEach((l) => l.world.copy(l.local).applyMatrix4(shop.matrixWorld))
    const now = pick()
    if (now !== picked) {
      picked = now
      uniforms.uPick.value = now ?? -9
      onPick?.(now)
    }
  })

  let stop = () => {}
  const label = (node, x, y, z) => {
    if (!node) return
    const l = { node, local: new THREE.Vector3(x, y, z), world: new THREE.Vector3() }
    labels.push(l)
    stage.label(node, l.world)
  }
  return {
    grow(ms = 2600) { stop(); stop = tween(ms, (t) => (uniforms.uGrow.value = t), { easing: ease.inOut }) },
    /** Étiquettes : initiales des mois devant la première rangée, années à gauche de chaque rangée. */
    labels(monthNodes, yearNodes) {
      const front = ((rows - 1) / 2) * ROW + RADIUS + 0.45
      monthNodes.forEach((node, col) => label(node, (col - 5.5) * COL, 0, front))
      yearNodes.forEach((node, row) => label(node, -6 * COL - 0.55, 0, (row - (rows - 1) / 2) * ROW))
    },
    dispose() { stop(); stage.dispose() },
  }
}

