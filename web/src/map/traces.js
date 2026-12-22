// Couche WebGL : tous les tracés à la fois, et les cases explorées en colonnes. Tout est calculé par la carte
// graphique : changer de mesure, filtrer une année ou rejouer l'histoire est immédiat.
import { program } from './gl'

const RAMP = 'uniform vec3 u_ramp[6]; vec3 ramp(float t){ float x = clamp(t, 0., 1.) * 5.; int i = int(min(floor(x), 4.)); return mix(u_ramp[i], u_ramp[i + 1], x - float(i)); }'

const LINE = ['a_pos', 'a_prev', 'a_next', 'a_meta', 'a_value']
const LINE_VS = `in vec3 a_pos; in vec3 a_prev; in vec3 a_next; in vec3 a_meta; in vec4 a_value;
uniform mat4 u_matrix; uniform vec2 u_viewport, u_range; uniform vec4 u_select; uniform float u_width, u_exag, u_now, u_pick, u_soft, u_swell, u_lift;
${RAMP}
out vec3 v_color; out float v_side, v_alpha;
vec4 at(vec3 p){ return u_matrix * vec4(p.xy, p.z * u_exag + 6., 1.); }
void main(){
  float when = a_meta.y + a_meta.z;
  bool shown = when <= u_now && a_meta.y >= u_range.x && a_meta.y <= u_range.y;
  if (!shown) { gl_Position = vec4(2., 2., 2., 1.); v_color = vec3(0.); v_side = 0.; v_alpha = 0.; return; }
  vec4 c = at(a_pos), p = at(a_prev), n = at(a_next);
  if (p.w <= 0.) p = c; if (n.w <= 0.) n = c;
  vec2 d = (n.xy / n.w - p.xy / p.w) * u_viewport;
  d = dot(d, d) > 1e-6 ? normalize(d) : vec2(1., 0.);
  float t = dot(a_value, u_select);
  float fresh = exp(-(u_now - when) * .55);            // les dernières sorties brillent plus fort
  float picked = u_pick < 0. ? 0. : step(abs(a_meta.y - u_pick), .5);
  float w = u_width * (1. + u_swell * t * 1.5 + 1.6 * fresh + 1.4 * picked);
  c.xy += vec2(-d.y, d.x) * a_meta.x * w / u_viewport * c.w;
  gl_Position = c;
  v_color = mix(ramp(t), vec3(1.), max(u_lift, max(.75 * fresh, .55 * picked)));
  v_side = a_meta.x;
  v_alpha = (u_pick < 0. ? 1. : mix(.22, 1., picked)) * mix(.8, 1., max(t, max(fresh, picked)));
}`
// u_soft : 0 le trait, 1 son halo, 2 un liseré sombre qui le détache d'un fond coloré
const LINE_FS = `in vec3 v_color; in float v_side, v_alpha; out vec4 o; uniform float u_soft;
void main(){ float e = 1. - abs(v_side); float a = v_alpha * (u_soft > 1.5 ? .7 * smoothstep(0., .7, e) : u_soft > .5 ? e * e * .42 : smoothstep(0., .6, e)); o = vec4(v_color * a, a); }`

const BOX = ['a_corner', 'a_normal', 'a_box', 'a_count']
const BOX_VS = `in vec3 a_corner; in vec3 a_normal; in vec3 a_box; in float a_count;
uniform mat4 u_matrix; uniform float u_side, u_exag, u_height, u_max, u_grow;
${RAMP}
out vec3 v_color; out float v_top, v_light, v_show, v_heat;
void main(){
  float t = sqrt(a_count / u_max);
  float h = (.03 + .97 * pow(t, 1.5)) * u_height * u_grow * min(1., a_count);
  v_heat = t;
  vec3 p = vec3(a_box.xy + a_corner.xy * u_side * .455, a_box.z * u_exag + (a_corner.z > .5 ? h : -30.));
  gl_Position = u_matrix * vec4(p, 1.);
  v_color = ramp(.06 + .94 * t); v_top = a_corner.z; v_show = a_count;
  v_light = a_normal.z > .5 ? 1.15 : .42 + .3 * max(0., dot(a_normal.xy, normalize(vec2(-.7, -.5))));
}`
// les cases rarement visitées restent translucides : la ville se devine dessous
const BOX_FS = `in vec3 v_color; in float v_top, v_light, v_show, v_heat; out vec4 o;
void main(){ if (v_show < .01) discard; float a = mix(.36, .94, sqrt(v_heat)) * mix(.55, 1., v_top); o = vec4(v_color * v_light * mix(.45, 1., v_top) * a, a); }`

/** Cube sans base : [x, y, z, nx, ny, nz] par sommet. */
function cube() {
  const faces = [[[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1], [0, 0, 1]], [[-1, -1, 0], [1, -1, 0], [1, -1, 1], [-1, -1, 1], [0, -1, 0]], [[1, -1, 0], [1, 1, 0], [1, 1, 1], [1, -1, 1], [1, 0, 0]],
    [[1, 1, 0], [-1, 1, 0], [-1, 1, 1], [1, 1, 1], [0, 1, 0]], [[-1, 1, 0], [-1, -1, 0], [-1, -1, 1], [-1, 1, 1], [-1, 0, 0]]]
  return new Float32Array(faces.flatMap(([a, b, c, d, n]) => [a, b, c, a, c, d].flatMap((p) => [...p, ...n])))
}

const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
/** Six couleurs régulièrement espacées à partir d'une liste quelconque. */
const six = (stops) => { const c = stops.map(rgb); return new Float32Array(Array.from({ length: 6 }, (_, k) => { const x = (k / 5) * (c.length - 1); const i = Math.min(c.length - 2, Math.floor(x)); return c[i].map((v, j) => v + (c[i + 1][j] - v) * (x - i)) }).flat()) }

export function createTraces({ frame, data, index, boxes, side }, { id = 'traces', exaggeration = 1 } = {}) {
  const state = { now: 1e6, range: [0, 1e6], pick: -1, select: [1, 0, 0, 0], width: 1.5, swell: 1, columns: 0, lines: 1, casing: 0 }
  const ramps = { line: six(['#4b3bff', '#ffffff']), box: six(['#4b3bff', '#ffffff']) }
  const counts = new Float32Array(boxes.length)
  const most = Math.max(...boxes.map((b) => b.runs.length), 1)
  let map, gl, line, box, lineVao, boxVao, countBuffer
  const buffers = []
  const make = (target, values, usage) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, values, usage ?? gl.STATIC_DRAW); buffers.push(b); return b }
  const pointers = (list, stride) => list.forEach(([loc, size, at]) => { gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, stride * 4, at * 4) })

  /** Visites de chaque case jusqu'à `now`, dans les années choisies. */
  function tally() {
    const last = Math.min(state.now, state.range[1] + 1)
    boxes.forEach((b, i) => {
      let n = 0
      for (const r of b.runs) { if (r >= last) break; if (r >= state.range[0]) n += Math.min(1, last - r) }
      counts[i] = n
    })
    gl.bindBuffer(gl.ARRAY_BUFFER, countBuffer)
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, counts)
  }
  let tallied = ''

  const layer = {
    id, type: 'custom', renderingMode: '3d',
    onAdd(m, context) {
      map = m
      gl = context
      line = program(gl, LINE_VS, LINE_FS, LINE)
      box = program(gl, BOX_VS, BOX_FS, BOX)
      lineVao = gl.createVertexArray()
      gl.bindVertexArray(lineVao)
      make(gl.ARRAY_BUFFER, data)
      pointers([[0, 3, 0], [1, 3, 3], [2, 3, 6], [3, 3, 9], [4, 4, 12]], 16)
      make(gl.ELEMENT_ARRAY_BUFFER, index)
      boxVao = gl.createVertexArray()
      gl.bindVertexArray(boxVao)
      make(gl.ARRAY_BUFFER, cube())
      pointers([[0, 3, 0], [1, 3, 3]], 6)
      make(gl.ARRAY_BUFFER, new Float32Array(boxes.flatMap((b) => [b.x, b.y, b.z])))
      pointers([[2, 3, 0]], 3)
      countBuffer = make(gl.ARRAY_BUFFER, counts, gl.DYNAMIC_DRAW)
      pointers([[3, 1, 0]], 1)
      gl.vertexAttribDivisor(2, 1)
      gl.vertexAttribDivisor(3, 1)
      gl.bindVertexArray(null)
      gl.bindBuffer(gl.ARRAY_BUFFER, null)
    },
    onRemove() {
      buffers.forEach((b) => gl.deleteBuffer(b))
      ;[lineVao, boxVao].forEach((v) => gl.deleteVertexArray(v))
      ;[line, box].forEach((x) => gl.deleteProgram(x.p))
    },
    render(_, args) {
      const matrix = new Float32Array(frame.matrix(args.defaultProjectionData.mainMatrix))
      const view = [gl.drawingBufferWidth, gl.drawingBufferHeight]
      const ratio = view[0] / map.getCanvas().clientWidth
      gl.disable(gl.CULL_FACE)
      gl.enable(gl.BLEND)

      if (state.columns > 0.01) {
        const version = `${state.now.toFixed(3)} ${state.range}`
        if (version !== tallied) { tally(); tallied = version }
        gl.enable(gl.DEPTH_TEST)
        gl.depthMask(true)
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
        gl.useProgram(box.p)
        gl.bindVertexArray(boxVao)
        gl.uniformMatrix4fv(box.u.u_matrix, false, matrix)
        gl.uniform3fv(box.u.u_ramp, ramps.box)
        const height = Math.max(240, Math.min(14000, 1750 * 2 ** (12.4 - map.getZoom()))) // hauteur stable à l'écran
        for (const [k, v] of Object.entries({ u_side: side, u_exag: exaggeration, u_height: height, u_max: most, u_grow: state.columns })) gl.uniform1f(box.u[k], v)
        gl.drawArraysInstanced(gl.TRIANGLES, 0, 30, boxes.length)
      }

      if (state.lines > 0.01) {
        gl.disable(gl.DEPTH_TEST)
        gl.depthMask(false)
        gl.useProgram(line.p)
        gl.bindVertexArray(lineVao)
        gl.uniformMatrix4fv(line.u.u_matrix, false, matrix)
        gl.uniform2f(line.u.u_viewport, ...view)
        gl.uniform2f(line.u.u_range, ...state.range)
        gl.uniform4f(line.u.u_select, ...state.select)
        gl.uniform3fv(line.u.u_ramp, ramps.line.map((v) => v * state.lines))
        const width = state.width * Math.max(0.95, Math.min(2.4, 2 ** ((map.getZoom() - 12.5) * 0.4))) * ratio
        const values = { u_exag: exaggeration, u_now: state.now, u_pick: state.pick, u_swell: state.swell, u_lift: state.casing * 0.3 }
        const draw = (soft, w) => {
          for (const [k, v] of Object.entries({ ...values, u_soft: soft, u_width: w })) if (line.u[k]) gl.uniform1f(line.u[k], v)
          gl.drawElements(gl.TRIANGLES, index.length, gl.UNSIGNED_INT, 0)
        }
        if (state.casing > 0.01) { gl.blendFunc(gl.ZERO, gl.ONE_MINUS_SRC_ALPHA); draw(2, width * 4.6) }
        gl.blendEquation(gl.MAX) // les tracés superposés gardent la couleur la plus vive, sans saturer
        draw(1, width * 4.6)
        draw(0, width * (1 + 1.4 * state.casing))
        gl.blendEquation(gl.FUNC_ADD)
        gl.depthMask(true)
      }
      gl.bindVertexArray(null)
    },
  }
  return {
    layer, state,
    colors({ line: l, box: b }) { if (l) ramps.line = six(l); if (b) ramps.box = six(b); map?.triggerRepaint() },
    repaint: () => map?.triggerRepaint(),
  }
}
