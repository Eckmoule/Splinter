// Couche WebGL : un mur de lumière dressé le long du tracé. Sa hauteur et sa couleur traduisent la mesure choisie.
import { localFrame, program } from './gl'

const NAMES = ['a_pos', 'a_ground', 'a_side', 'a_dist', 'a_prev', 'a_next', 'a_from', 'a_to']
const ATTRIBUTES = `in vec2 a_pos; in float a_ground; in float a_side; in float a_dist; in vec3 a_prev; in vec3 a_next; in vec4 a_from; in vec4 a_to;
uniform mat4 u_matrix; uniform float u_mix, u_height, u_exag, u_sink, u_rise, u_length;
out vec3 v_color; out float v_side; out float v_dist;
float grown(float d){ float k = .12; return clamp((u_rise * (1. + k) - d / u_length) / k, 0., 1.); } // le mur se lève du départ vers l'arrivée`

const WALL_VS = `${ATTRIBUTES}
void main(){
  vec4 m = mix(a_from, a_to, u_mix);
  float z = a_ground * u_exag + (a_side > .5 ? m.a * u_height * grown(a_dist) : -u_sink);
  gl_Position = u_matrix * vec4(a_pos, z, 1.);
  v_color = m.rgb; v_side = a_side; v_dist = a_dist;
}`
const LINE_VS = `${ATTRIBUTES}
uniform vec2 u_viewport; uniform float u_width;
void main(){
  vec4 m = mix(a_from, a_to, u_mix);
  float h = m.a * u_height * grown(a_dist);
  vec4 c = u_matrix * vec4(a_pos, a_ground * u_exag + h, 1.);
  vec4 p = u_matrix * vec4(a_prev.xy, a_prev.z * u_exag + h, 1.);
  vec4 n = u_matrix * vec4(a_next.xy, a_next.z * u_exag + h, 1.);
  if (p.w <= 0.) p = c; if (n.w <= 0.) n = c;
  vec2 d = (n.xy / n.w - p.xy / p.w) * u_viewport;
  d = dot(d, d) > 1e-6 ? normalize(d) : vec2(1., 0.);
  v_side = a_side * 2. - 1.;
  c.xy += vec2(-d.y, d.x) * v_side * u_width / u_viewport * c.w;
  gl_Position = c; v_color = m.rgb; v_dist = a_dist;
}`
// au-delà de u_head (mètres parcourus), le tracé est en veilleuse ; u_head < 0 : tout est allumé
const LIT = `in vec3 v_color; in float v_side; in float v_dist; out vec4 o; uniform float u_head, u_time, u_length, u_soft;
float lit(float d){ return u_head < 0. ? 1. : mix(.16, 1., 1. - smoothstep(u_head - u_length * .002, u_head + u_length * .002, d)); }
float pulse(float d){ float x = fract(d / (u_length * .34) - u_time * .07) - .5; return exp(-x * x * 900.); }`
const WALL_FS = `${LIT}
void main(){
  float a = (.05 + .46 * v_side * v_side + .38 * pulse(v_dist) * v_side) * lit(v_dist);
  o = vec4(v_color * a, a * .5);
}`
const LINE_FS = `${LIT}
void main(){
  float e = 1. - abs(v_side);
  float a = (u_soft > .5 ? e * e * .34 : smoothstep(0., .55, e)) * lit(v_dist);
  vec3 c = mix(v_color, vec3(1.), u_soft > .5 ? 0. : .25 + .6 * pulse(v_dist));
  o = vec4(c * a, a * (u_soft > .5 ? .2 : .9));
}`

const STRIDE = 11 * 4
export function createRibbon(id = 'ribbon') {
  const state = { height: 80, exag: 1, rise: 0, mix: 1, head: -1, time: 0, length: 1, width: 3 }
  let map, gl, wall, rim, vao, shape, from, to
  let geometry = null // { n, data: Float32Array, frame, xy, ground }
  let colors = null // { from, to } : Float32Array (rgb + hauteur) par sommet
  let dirty = { shape: false, colors: false }
  let matrix = null
  const listeners = new Set()

  function upload() {
    gl.bindVertexArray(vao)
    if (dirty.shape) {
      gl.bindBuffer(gl.ARRAY_BUFFER, shape)
      gl.bufferData(gl.ARRAY_BUFFER, geometry.data, gl.DYNAMIC_DRAW)
      ;[[0, 2, 0], [1, 1, 2], [2, 1, 3], [3, 1, 4], [4, 3, 5], [5, 3, 8]].forEach(([loc, size, at]) => {
        gl.enableVertexAttribArray(loc)
        gl.vertexAttribPointer(loc, size, gl.FLOAT, false, STRIDE, at * 4)
      })
    }
    if (dirty.colors) {
      ;[[from, colors.from, 6], [to, colors.to, 7]].forEach(([buffer, data, loc]) => {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW)
        gl.enableVertexAttribArray(loc)
        gl.vertexAttribPointer(loc, 4, gl.FLOAT, false, 0, 0)
      })
    }
    dirty = { shape: false, colors: false }
  }

  const layer = {
    id, type: 'custom', renderingMode: '3d',
    onAdd(m, context) {
      map = m
      gl = context
      wall = program(gl, WALL_VS, WALL_FS, NAMES)
      rim = program(gl, LINE_VS, LINE_FS, NAMES)
      vao = gl.createVertexArray()
      ;[shape, from, to] = [gl.createBuffer(), gl.createBuffer(), gl.createBuffer()]
      dirty = { shape: true, colors: true }
    },
    onRemove() {
      ;[shape, from, to].forEach((b) => gl.deleteBuffer(b))
      gl.deleteVertexArray(vao)
      ;[wall, rim].forEach((x) => gl.deleteProgram(x.p))
      gl = null
    },
    render(_, args) {
      if (!geometry || !colors) return
      if (dirty.shape || dirty.colors) upload()
      matrix = geometry.frame.matrix(args.defaultProjectionData.mainMatrix)
      const view = [gl.drawingBufferWidth, gl.drawingBufferHeight]
      const ratio = view[0] / map.getCanvas().clientWidth
      gl.bindVertexArray(vao)
      gl.enable(gl.DEPTH_TEST)
      gl.depthMask(false)
      gl.disable(gl.CULL_FACE)
      gl.enable(gl.BLEND)
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
      const draw = ({ p, u }, extra = {}) => {
        gl.useProgram(p)
        gl.uniformMatrix4fv(u.u_matrix, false, new Float32Array(matrix))
        const values = { u_mix: state.mix, u_height: state.height, u_exag: state.exag, u_sink: state.height * 0.35, u_rise: state.rise, u_length: state.length, u_head: state.head, u_time: state.time, ...extra }
        for (const [k, v] of Object.entries(values)) if (u[k]) gl.uniform1f(u[k], v)
        if (u.u_viewport) gl.uniform2f(u.u_viewport, ...view)
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, geometry.n * 2)
      }
      draw(wall)
      draw(rim, { u_width: state.width * 4.5 * ratio, u_soft: 1 })
      draw(rim, { u_width: state.width * ratio, u_soft: 0 })
      gl.depthMask(true)
      gl.bindVertexArray(null)
      listeners.forEach((fn) => fn())
    },
  }

  return {
    layer, state,
    /** Tracé : longitudes, latitudes, altitudes du sol (m) et distances cumulées (m). */
    setPath({ lon, lat, ground, dist }) {
      const n = lon.length
      const frame = localFrame([lon[n >> 1], lat[n >> 1]])
      const xy = lon.map((x, i) => frame.xy(x, lat[i]))
      const data = new Float32Array(n * 22)
      geometry = { n, data, frame, xy, ground }
      for (let i = 0; i < n; i++) for (let k = 0; k < 2; k++) data.set([xy[i][0], xy[i][1], 0, k, dist[i]], (i * 2 + k) * 11)
      state.length = dist.at(-1) || 1
      this.setGround(ground)
    },
    /** Recale le pied du mur sur le relief affiché. */
    setGround(ground) {
      if (!geometry) return
      const { n, data, xy } = geometry
      geometry.ground = Float32Array.from(ground)
      for (let i = 0; i < n; i++) {
        const [a, b] = [Math.max(0, i - 1), Math.min(n - 1, i + 1)]
        for (let k = 0; k < 2; k++) {
          const o = (i * 2 + k) * 11
          data[o + 2] = ground[i]
          data.set([xy[a][0], xy[a][1], ground[a], xy[b][0], xy[b][1], ground[b]], o + 5)
        }
      }
      dirty.shape = true
      map?.triggerRepaint()
    },
    /** Couleur (0-1) et hauteur relative (0-1) de chaque point : [r, g, b, h] à la suite. Transition : faire varier state.mix. */
    setColors(values, instant) {
      const full = new Float32Array(values.length * 2)
      for (let i = 0; i < values.length / 4; i++) for (let k = 0; k < 2; k++) full.set(values.subarray(i * 4, i * 4 + 4), (i * 2 + k) * 4)
      colors = { from: instant || !colors || colors.to.length !== full.length ? full : colors.to, to: full }
      dirty.colors = true
      map?.triggerRepaint()
    },
    /** Position à l'écran (px) du sommet du mur au point i (peut être fractionnaire), ou null s'il est derrière la caméra. */
    screen(i, lift = 1) {
      if (!geometry || !matrix || !colors) return null
      const a = Math.max(0, Math.min(geometry.n - 1, Math.floor(i)))
      const b = Math.min(geometry.n - 1, a + 1)
      const k = i - a
      const mix = (u, v) => u + (v - u) * k
      const x = mix(geometry.xy[a][0], geometry.xy[b][0])
      const y = mix(geometry.xy[a][1], geometry.xy[b][1])
      const z = mix(geometry.ground[a], geometry.ground[b]) * state.exag + mix(colors.to[a * 8 + 3], colors.to[b * 8 + 3]) * state.height * lift
      const w = matrix[3] * x + matrix[7] * y + matrix[11] * z + matrix[15]
      if (w <= 0) return null
      const { clientWidth, clientHeight } = map.getCanvas()
      return { x: (((matrix[0] * x + matrix[4] * y + matrix[8] * z + matrix[12]) / w + 1) / 2) * clientWidth, y: ((1 - (matrix[1] * x + matrix[5] * y + matrix[9] * z + matrix[13]) / w) / 2) * clientHeight }
    },
    onRender(fn) { listeners.add(fn); return () => listeners.delete(fn) },
  }
}
