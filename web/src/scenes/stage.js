// Socle commun des scènes 3D : rendu, halo lumineux, caméra, étiquettes HTML, pause hors de l'écran.
// Le fond est noir et le canevas est fondu en mode « écran » (CSS) : seul ce qui brille apparaît.
import * as THREE from 'three'
import { Line2 } from 'three/addons/lines/Line2.js'
import { LineGeometry } from 'three/addons/lines/LineGeometry.js'
import { LineMaterial } from 'three/addons/lines/LineMaterial.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { damp, light, still } from '../lib/motion'

export { THREE }
export const color = (v) => new THREE.Color(v)

// Un seul pixel invalide (NaN) noircirait toute l'image une fois étalé par le halo : on l'écarte avant.
const CLEAN = {
  uniforms: { tDiffuse: { value: null } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: 'uniform sampler2D tDiffuse; varying vec2 vUv; void main(){ vec3 c = texture2D(tDiffuse, vUv).rgb; gl_FragColor = vec4(all(greaterThanEqual(c, vec3(0.))) ? min(c, vec3(40.)) : vec3(0.), 1.); }',
}

/**
 * Crée une scène dans `el`. `bloom` : [force, rayon, seuil] ou null.
 * Renvoie { scene, camera, renderer, pointer, size, onFrame, onResize, label, dispose }.
 */
export function createStage(el, { fov = 42, near = 0.1, far = 500, bloom = [0.7, 0.65, 0.08], blend = true } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: !bloom, powerPreference: 'high-performance' })
  renderer.setClearColor(0x000000, 1)
  renderer.domElement.style.cssText = `position:absolute;inset:0;width:100%;height:100%;display:block;${blend ? 'mix-blend-mode:screen;' : ''}`
  el.prepend(renderer.domElement)

  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(fov, 1, near, far)
  const size = { w: 1, h: 1 }
  const pointer = { x: 0, y: 0, tx: 0, ty: 0, inside: false }
  const frames = new Set()
  const resizers = new Set()
  const labels = new Map()

  let composer = null
  let bloomPass = null
  if (bloom) {
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: light ? 0 : 4 })
    composer = new EffectComposer(renderer, target)
    composer.addPass(new RenderPass(scene, camera))
    composer.addPass(new ShaderPass(CLEAN))
    bloomPass = new UnrealBloomPass(new THREE.Vector2(1, 1), ...bloom)
    composer.addPass(bloomPass)
    composer.addPass(new OutputPass())
  }

  const resize = () => {
    const { width, height } = el.getBoundingClientRect()
    if (width < 2 || height < 2) return
    size.w = width
    size.h = height
    const dpr = Math.min(devicePixelRatio, light ? 1.5 : 2)
    renderer.setPixelRatio(dpr)
    renderer.setSize(width, height, false)
    composer?.setPixelRatio(dpr)
    composer?.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    resizers.forEach((fn) => fn(size))
    draw(0)
  }

  // --- étiquettes HTML accrochées à un point de la scène
  const v = new THREE.Vector3()
  const place = () => {
    labels.forEach((point, node) => {
      v.copy(point).project(camera)
      const visible = v.z < 1 && Math.abs(v.x) < 1.02 && Math.abs(v.y) < 1.02 // jamais par-dessus le reste de la page
      node.style.transform = `translate(-50%, -50%) translate(${((v.x + 1) / 2) * size.w}px, ${((1 - v.y) / 2) * size.h}px)`
      node.style.visibility = visible ? 'visible' : 'hidden'
    })
  }

  let raf = 0
  let last = 0
  let time = 0
  let onScreen = true
  let dead = false
  function draw(dt) {
    if (dead) return
    frames.forEach((fn) => fn(time, dt))
    if (composer) composer.render()
    else renderer.render(scene, camera)
    place()
  }
  const loop = (now) => {
    raf = requestAnimationFrame(loop)
    const dt = Math.min(0.05, (now - last) / 1000 || 0)
    last = now
    pointer.x = damp(pointer.x, pointer.tx, 5, dt)
    pointer.y = damp(pointer.y, pointer.ty, 5, dt)
    // animations coupées : le temps s'arrête, la scène reste manipulable
    if (!still.value) time += dt
    draw(dt)
  }
  const update = () => {
    cancelAnimationFrame(raf)
    if (!dead && onScreen && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(loop) }
  }

  const ro = new ResizeObserver(resize)
  ro.observe(el)
  const io = new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; update() }, { rootMargin: '80px' })
  io.observe(el)
  document.addEventListener('visibilitychange', update)
  const move = (e) => {
    const r = el.getBoundingClientRect()
    pointer.tx = ((e.clientX - r.left) / r.width) * 2 - 1
    pointer.ty = -(((e.clientY - r.top) / r.height) * 2 - 1)
    pointer.inside = true
  }
  const leave = () => { pointer.tx = pointer.ty = 0; pointer.inside = false }
  el.addEventListener('pointermove', move)
  el.addEventListener('pointerleave', leave)
  resize()
  update()

  return {
    scene, camera, renderer, pointer, size, bloom: bloomPass,
    get time() { return time },
    onFrame: (fn) => { frames.add(fn); return () => frames.delete(fn) },
    onResize: (fn) => { resizers.add(fn); fn(size); return () => resizers.delete(fn) },
    label: (node, point) => { if (node) labels.set(node, point) },
    unlabel: (node) => labels.delete(node),
    dispose() {
      dead = true
      cancelAnimationFrame(raf)
      ro.disconnect()
      io.disconnect()
      document.removeEventListener('visibilitychange', update)
      el.removeEventListener('pointermove', move)
      el.removeEventListener('pointerleave', leave)
      scene.traverse((o) => {
        o.geometry?.dispose()
        ;[o.material].flat().forEach((m) => { m?.map?.dispose(); m?.dispose?.() })
      })
      composer?.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    },
  }
}

// --- briques partagées ---------------------------------------------------------------------------

/** Matériau additif (lumière) à partir de deux petits programmes. */
export function glowMaterial({ vertex, fragment, uniforms = {}, side = THREE.DoubleSide, blending = THREE.AdditiveBlending, depthTest = true }) {
  return new THREE.ShaderMaterial({
    uniforms: { uT: { value: 0 }, ...uniforms }, vertexShader: vertex, fragmentShader: fragment, transparent: true, depthWrite: false, depthTest, side, blending,
  })
}

/** Ligne épaisse (en pixels). `points` : [x, y, z, x, y, z, ...] ; `colors` facultatif (r, v, b par point). */
export function line(points, { width = 2, stroke = '#ffffff', opacity = 1, colors = null, dashed = null } = {}) {
  const geometry = new LineGeometry()
  geometry.setPositions(points)
  if (colors) geometry.setColors(colors)
  const material = new LineMaterial({ color: colors ? 0xffffff : stroke, linewidth: width, transparent: true, opacity, vertexColors: !!colors, depthWrite: false,
    ...(dashed ? { dashed: true, dashSize: dashed[0], gapSize: dashed[1] } : {}) })
  const mesh = new Line2(geometry, material)
  if (dashed) mesh.computeLineDistances()
  return mesh
}

export function circle(radius, { y = 0, segments = 160, ...style } = {}) {
  const pts = []
  for (let i = 0; i <= segments; i++) {
    const a = (i / segments) * Math.PI * 2
    pts.push(Math.cos(a) * radius, y, Math.sin(a) * radius)
  }
  return line(pts, style)
}

let dotTexture = null
/** Texture ronde et douce pour les points lumineux. */
function softDot() {
  if (dotTexture) return dotTexture
  const c = document.createElement('canvas')
  c.width = c.height = 64
  const g = c.getContext('2d')
  const r = g.createRadialGradient(32, 32, 0, 32, 32, 32)
  r.addColorStop(0, 'rgba(255,255,255,1)')
  r.addColorStop(0.25, 'rgba(255,255,255,.75)')
  r.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = r
  g.fillRect(0, 0, 64, 64)
  dotTexture = new THREE.CanvasTexture(c)
  dotTexture.dispose = () => {} // partagée entre les scènes : jamais libérée
  return dotTexture
}
export function glowSprite(tint, scale = 1, opacity = 1) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: softDot(), color: tint, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false }))
  s.scale.setScalar(scale)
  return s
}

/** Dégradé continu : t de 0 à 1 -> couleur. */
export function ramp(stops) {
  const list = stops.map((s) => new THREE.Color(s))
  return (t, target = new THREE.Color()) => {
    const x = Math.max(0, Math.min(0.9999, t)) * (list.length - 1)
    return target.copy(list[Math.floor(x)]).lerp(list[Math.floor(x) + 1], x % 1)
  }
}
/** Même dégradé en CSS (pour les légendes). */
export const cssRamp = (stops, angle = '90deg') => `linear-gradient(${angle}, ${stops.join(', ')})`

/** Poussière lumineuse qui monte lentement dans un cylindre. */
export function dust(count, radius, height, tint, size = 0.05) {
  const pos = new Float32Array(count * 3)
  const seed = new Float32Array(count)
  for (let i = 0; i < count; i++) {
    const a = Math.random() * Math.PI * 2
    const r = Math.sqrt(Math.random()) * radius
    pos.set([Math.cos(a) * r, Math.random() * height, Math.sin(a) * r], i * 3)
    seed[i] = Math.random()
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geometry.setAttribute('seed', new THREE.BufferAttribute(seed, 1))
  const material = glowMaterial({
    uniforms: { uColor: { value: color(tint) }, uH: { value: height }, uSize: { value: size }, uPx: { value: 1 } },
    vertex: `attribute float seed; uniform float uT, uH, uSize, uPx; varying float vA;
      void main(){ vec3 p = position; p.y = mod(p.y + uT * (.06 + seed * .16), uH); p.x += sin(uT * .3 + seed * 40.) * .06;
        float k = p.y / uH; vA = sin(k * 3.1416) * (.35 + .65 * seed);
        vec4 m = modelViewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * m; gl_PointSize = uSize * (.5 + seed) * uPx / -m.z; }`,
    fragment: `uniform vec3 uColor; varying float vA; void main(){ float d = length(gl_PointCoord - .5); gl_FragColor = vec4(uColor, smoothstep(.5, .0, d) * vA); }`,
  })
  const points = new THREE.Points(geometry, material)
  points.frustumCulled = false
  return points
}
