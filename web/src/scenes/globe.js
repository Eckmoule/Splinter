// Globe en points lumineux : jusqu'où mèneraient tes kilomètres, en ligne droite depuis chez toi.
import land from 'world-atlas/land-110m.json'
import { feature } from 'topojson-client'
import { clamp, damp, ease, lerp, tween } from '../lib/motion'
import { THREE, color, createStage, glowMaterial, glowSprite, line } from './stage'

const R = 2
const EARTH_KM = 6371
const rad = (d) => (d * Math.PI) / 180
const onSphere = (lat, lon, r = R, v = new THREE.Vector3()) =>
  v.set(Math.cos(rad(lat)) * Math.sin(rad(lon)) * r, Math.sin(rad(lat)) * r, Math.cos(rad(lat)) * Math.cos(rad(lon)) * r)

/** Points régulièrement répartis sur les terres émergées (carte peinte dans un canevas puis relue). */
function landDots(step) {
  const c = document.createElement('canvas')
  c.width = 1440
  c.height = 720
  const g = c.getContext('2d', { willReadFrequently: true })
  g.fillStyle = '#fff'
  g.beginPath()
  for (const f of feature(land, land.objects.land).features) {
    for (const polygon of f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates) {
      for (const ring of polygon) {
        ring.forEach(([lon, lat], i) => g[i ? 'lineTo' : 'moveTo']((lon + 180) * 4, (90 - lat) * 4))
        g.closePath()
      }
    }
  }
  g.fill('evenodd')
  const px = g.getImageData(0, 0, 1440, 720).data
  const out = []
  for (let lat = -58; lat <= 84; lat += step) {
    const count = Math.max(1, Math.round((360 * Math.cos(rad(lat))) / step))
    for (let i = 0; i < count; i++) {
      const lon = -180 + (360 * (i + (Math.round(lat / step) % 2 ? 0.5 : 0))) / count
      if (px[4 * (Math.min(719, Math.round((90 - lat) * 4)) * 1440 + (Math.round((lon + 180) * 4) % 1440)) + 3] > 120) out.push(lat, lon)
    }
  }
  return out
}

/** Cercle de rayon `km` autour d'un point, posé sur la sphère. */
function ringPoints(center, km, r = R * 1.004) {
  const c = center.clone().normalize()
  const u = new THREE.Vector3(0, 1, 0).cross(c).normalize()
  const v = c.clone().cross(u)
  const a = km / EARTH_KM
  const pts = []
  for (let i = 0; i <= 180; i++) {
    const t = (i / 180) * Math.PI * 2
    pts.push(...c.clone().multiplyScalar(Math.cos(a)).addScaledVector(u, Math.sin(a) * Math.cos(t)).addScaledVector(v, Math.sin(a) * Math.sin(t)).multiplyScalar(r).toArray())
  }
  return pts
}

/** `zones` : [{ km, tint, city: {lat, lon} | null }], de la plus petite à la plus grande. */
export function globeScene(el, { home, zones }) {
  const stage = createStage(el, { fov: 32, bloom: [0.3, 0.5, 0.3] })
  const { scene, camera, pointer } = stage
  const globe = new THREE.Group()
  scene.add(globe)
  const h = onSphere(home.lat, home.lon)
  const reach = { uKm1: { value: 0 }, uKm2: { value: 0 } }

  // --- océan (masque l'arrière du globe) et atmosphère
  globe.add(new THREE.Mesh(new THREE.SphereGeometry(R * 0.985, 64, 48), new THREE.ShaderMaterial({
    vertexShader: 'varying vec3 vN, vV; void main(){ vec4 m = modelViewMatrix * vec4(position, 1.); vN = normalize(normalMatrix * normal); vV = normalize(-m.xyz); gl_Position = projectionMatrix * m; }',
    fragmentShader: 'varying vec3 vN, vV; void main(){ float f = pow(1. - max(0., dot(vN, vV)), 2.6); gl_FragColor = vec4(mix(vec3(.004, .012, .028), vec3(.10, .24, .55), f), 1.); }',
  })))
  const halo = new THREE.Mesh(new THREE.SphereGeometry(R * 1.16, 64, 48), glowMaterial({
    side: THREE.BackSide,
    vertex: 'varying vec3 vN, vV; void main(){ vec4 m = modelViewMatrix * vec4(position, 1.); vN = normalize(normalMatrix * normal); vV = normalize(-m.xyz); gl_Position = projectionMatrix * m; }',
    fragment: 'varying vec3 vN, vV; void main(){ float f = max(0., dot(-vN, vV)); gl_FragColor = vec4(.30, .50, 1., pow(f, 3.4) * 1.1); }',
  }))
  scene.add(halo)

  // --- terres
  const flat = landDots(1.55)
  const pos = new Float32Array((flat.length / 2) * 3)
  const far = new Float32Array(flat.length / 2)
  const v = new THREE.Vector3()
  const c = h.clone().normalize()
  for (let i = 0; i < far.length; i++) {
    onSphere(flat[i * 2], flat[i * 2 + 1], R, v).toArray(pos, i * 3)
    far[i] = Math.acos(clamp(v.normalize().dot(c), -1, 1)) * EARTH_KM
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geometry.setAttribute('far', new THREE.BufferAttribute(far, 1))
  const dots = new THREE.Points(geometry, glowMaterial({
    uniforms: { ...reach, uC1: { value: color(zones[0].tint) }, uC2: { value: color(zones[1].tint) }, uPx: { value: 1 } },
    vertex: `attribute float far; uniform float uKm1, uKm2, uPx, uT; uniform vec3 uC1, uC2; varying vec3 vC; varying float vA;
      void main(){ vec4 m = modelViewMatrix * vec4(position, 1.); vec3 n = normalize(normalMatrix * normalize(position)); float face = dot(n, normalize(-m.xyz));
        float in1 = 1. - smoothstep(uKm1 - 60., uKm1 + 60., far), in2 = 1. - smoothstep(uKm2 - 60., uKm2 + 60., far);
        float wave = exp(-pow((far - mod(uT * 900., 9000.)) / 260., 2.)) * in2;
        vC = mix(mix(vec3(.16, .30, .52), uC2, in2 * .85), uC1, in1); vC += wave * mix(uC2, vec3(1.), .3) * .45;
        vA = smoothstep(.0, .35, face) * mix(.55, 1., in2); gl_Position = projectionMatrix * m; gl_PointSize = (.026 + .010 * in1 + .008 * wave) * uPx / -m.z; }`,
    fragment: 'varying vec3 vC; varying float vA; void main(){ float d = length(gl_PointCoord - .5); if (d > .5) discard; gl_FragColor = vec4(vC, vA * smoothstep(.5, .3, d)); }',
  }))
  globe.add(dots)

  // --- cercles de portée, trajets vers la dernière ville atteinte, domicile
  const rings = zones.map((z, i) => {
    const ring = line(ringPoints(h, 10), { width: i ? 2 : 2.6, stroke: z.tint, opacity: 0.95 })
    ring.frustumCulled = false
    globe.add(ring)
    return ring
  })
  zones.forEach((z) => {
    if (!z.city) return
    const to = onSphere(z.city.lat, z.city.lon)
    const angle = h.angleTo(to)
    const pts = []
    for (let i = 0; i <= 80; i++) {
      const k = i / 80
      const s = Math.sin(angle) || 1
      const p = h.clone().multiplyScalar(Math.sin((1 - k) * angle) / s).addScaledVector(to, Math.sin(k * angle) / s)
      pts.push(...p.setLength(R * (1.006 + 0.16 * angle * Math.sin(Math.PI * k))).toArray())
    }
    globe.add(line(pts, { width: 1.8, stroke: z.tint, opacity: 0.85, dashed: [0.07, 0.05] }))
  })
  const beacon = glowSprite('#ffffff', 0.22)
  beacon.position.copy(h).multiplyScalar(1.01)
  globe.add(beacon)

  // --- orientation : le domicile face à toi, rotation à la souris
  const base = { yaw: -rad(home.lon) - 0.5, pitch: rad(home.lat) - 0.42 }
  const turn = { yaw: 0, pitch: 0, vx: 0 }
  let drag = null
  const down = (e) => { drag = [e.clientX, e.clientY]; el.setPointerCapture?.(e.pointerId); el.style.cursor = 'grabbing' }
  const drift = (e) => {
    if (!drag) return
    turn.vx = (e.clientX - drag[0]) * 0.005
    turn.yaw += turn.vx
    turn.pitch = clamp(turn.pitch + (e.clientY - drag[1]) * 0.004, -0.9, 0.9)
    drag = [e.clientX, e.clientY]
  }
  const up = () => { drag = null; el.style.cursor = 'grab' }
  el.style.cursor = 'grab'
  el.addEventListener('pointerdown', down)
  el.addEventListener('pointermove', drift)
  el.addEventListener('pointerup', up)
  el.addEventListener('pointercancel', up)

  let distance = 8
  stage.onResize(({ w, h: height }) => {
    const tan = Math.tan((camera.fov * Math.PI) / 360)
    distance = (R * 1.16) / Math.sin(Math.atan(tan * Math.min(1, w / height)))
    camera.position.set(0, 0, distance)
    dots.material.uniforms.uPx.value = height / (2 * tan)
  })

  const pins = []
  const q = new THREE.Vector3()
  stage.onFrame((time, dt) => {
    if (!drag) {
      turn.yaw += turn.vx
      turn.vx = damp(turn.vx, 0, 3, dt)
      turn.yaw = damp(turn.yaw, 0, 0.25, dt) // revient doucement vers chez toi
      turn.pitch = damp(turn.pitch, 0, 0.4, dt)
    }
    globe.rotation.set(base.pitch + turn.pitch - pointer.y * 0.05, base.yaw + turn.yaw + Math.sin(time * 0.12) * 0.28 + pointer.x * 0.06, 0)
    globe.updateMatrixWorld(true)
    dots.material.uniforms.uT.value = time
    beacon.scale.setScalar(0.2 + 0.06 * Math.sin(time * 3))
    pins.forEach((pin) => {
      pin.world.copy(pin.local).applyMatrix4(globe.matrixWorld)
      const facing = q.copy(pin.world).normalize().dot(v.copy(camera.position).sub(pin.world).normalize())
      pin.node.style.opacity = clamp((facing - 0.08) * 6)
    })
  })

  let stop = () => {}
  function expand(ms = 2600) {
    stop()
    stop = tween(ms, (t) => {
      ;[reach.uKm1, reach.uKm2].forEach((u, i) => {
        u.value = lerp(0, zones[i].km, t)
        rings[i].geometry.setPositions(ringPoints(h, Math.max(10, u.value)))
      })
    }, { easing: ease.inOut })
  }
  return {
    expand,
    pin(node, lat, lon) { const p = { node, local: onSphere(lat, lon, R * 1.03), world: new THREE.Vector3() }; pins.push(p); stage.label(node, p.world) },
    dispose() {
      stop()
      el.removeEventListener('pointerdown', down)
      el.removeEventListener('pointermove', drift)
      el.removeEventListener('pointerup', up)
      el.removeEventListener('pointercancel', up)
      stage.dispose()
    },
  }
}
