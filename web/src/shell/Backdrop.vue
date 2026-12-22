<script setup>
// Fond vivant : nébuleuse lente aux couleurs de la page, calculée à basse résolution (coût négligeable).
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { current } from '../lib/router'
import { light, still } from '../lib/motion'

const canvas = ref(null)
const FRAG = `precision highp float;
uniform vec2 uRes; uniform float uT; uniform vec3 uA; uniform vec3 uB;
float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y); }
float fbm(vec2 p){ float v = 0., a = .5; for (int i = 0; i < 5; i++) { v += a * noise(p); p = p * 2.03 + 17.1; a *= .5; } return v; }
void main(){
  vec2 uv = gl_FragCoord.xy / uRes, p = (gl_FragCoord.xy - .5 * uRes) / uRes.y;
  float t = uT * .018;
  vec2 q = vec2(fbm(p * 1.5 + t), fbm(p * 1.5 - t + 4.2));
  float f = fbm(p * 1.7 + q * 1.5 + vec2(t, -t * .6));
  float g = fbm(p * 2.3 - q * 1.2 - vec2(t * .7, t));
  vec3 col = mix(vec3(.010, .019, .038), vec3(.020, .042, .075), uv.y);
  col += uA * pow(smoothstep(.40, .95, f), 1.7) * .34 * smoothstep(-.25, 1., uv.y);
  col += uB * pow(smoothstep(.44, .95, g), 2.) * .22 * smoothstep(1.25, .1, uv.y);
  vec2 s = p * 46.; vec2 id = floor(s); float h = hash(id);
  if (h > .965) { vec2 o = fract(s) - .5 - (vec2(hash(id + 3.1), hash(id + 7.7)) - .5) * .6;
    col += mix(uA, vec3(1.), .5) * smoothstep(.10, .0, length(o)) * (.35 + .3 * sin(uT * (.4 + h) + h * 90.)); }
  col *= 1. - .45 * dot(p * .72, p * .72);
  gl_FragColor = vec4(col, 1.);
}`
const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)

let raf = 0
let stop = () => {}
onMounted(() => {
  const gl = canvas.value.getContext('webgl', { antialias: false, depth: false, powerPreference: 'low-power' })
  if (!gl) return
  const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s }
  const prog = gl.createProgram()
  gl.attachShader(prog, shader(gl.VERTEX_SHADER, 'attribute vec2 a; void main(){ gl_Position = vec4(a, 0., 1.); }'))
  gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FRAG))
  gl.linkProgram(prog)
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return
  gl.useProgram(prog)
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  gl.enableVertexAttribArray(0)
  gl.bindAttribLocation(prog, 0, 'a')
  gl.vertexAttribPointer(gl.getAttribLocation(prog, 'a'), 2, gl.FLOAT, false, 0, 0)
  const u = (n) => gl.getUniformLocation(prog, n)
  const [uRes, uT, uA, uB] = ['uRes', 'uT', 'uA', 'uB'].map(u)
  let [a, b] = [rgb(current.value.accent), rgb(current.value.accent2)]
  let last = 0
  const resize = () => {
    const k = light ? 0.35 : 0.5
    canvas.value.width = Math.round(innerWidth * k)
    canvas.value.height = Math.round(innerHeight * k)
    gl.viewport(0, 0, canvas.value.width, canvas.value.height)
    last = 0
  }
  const draw = (now) => {
    const [ta, tb] = [rgb(current.value.accent), rgb(current.value.accent2)]
    a = a.map((v, i) => v + (ta[i] - v) * 0.04)
    b = b.map((v, i) => v + (tb[i] - v) * 0.04)
    gl.uniform2f(uRes, canvas.value.width, canvas.value.height)
    gl.uniform1f(uT, now / 1000 + 40)
    gl.uniform3fv(uA, a)
    gl.uniform3fv(uB, b)
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }
  const loop = (now) => { // 30 images par seconde suffisent à un fond lent
    raf = requestAnimationFrame(loop)
    if (document.hidden || now - last < 32) return
    last = now
    draw(now)
  }
  const start = () => { cancelAnimationFrame(raf); if (still.value) { a = rgb(current.value.accent); b = rgb(current.value.accent2); draw(0) } else raf = requestAnimationFrame(loop) }
  addEventListener('resize', resize)
  resize()
  start()
  const unwatch = watch([still, current], start)
  stop = () => { cancelAnimationFrame(raf); removeEventListener('resize', resize); unwatch(); gl.getExtension('WEBGL_lose_context')?.loseContext() }
})
onBeforeUnmount(() => stop())
</script>

<template><canvas ref="canvas" class="backdrop" aria-hidden="true" /></template>

<style scoped>.backdrop { position: fixed; inset: 0; width: 100vw; height: 100vh; z-index: -1; background: var(--bg); }</style>
