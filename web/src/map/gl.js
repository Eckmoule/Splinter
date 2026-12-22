// Petits outils WebGL communs aux couches dessinées à la main sur la carte.
import { MercatorCoordinate } from 'maplibre-gl'

export function program(gl, vs, fs, attributes) {
  const p = gl.createProgram()
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type)
    gl.shaderSource(s, `#version 300 es\nprecision highp float;\n${src}`)
    gl.compileShader(s)
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s))
    gl.attachShader(p, s)
  }
  attributes.forEach((n, i) => gl.bindAttribLocation(p, i, n))
  gl.linkProgram(p)
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p))
  const u = {}
  for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
    const name = gl.getActiveUniform(p, i).name.replace('[0]', '')
    u[name] = gl.getUniformLocation(p, name)
  }
  return { p, u }
}

/** Produit de matrices 4x4 (colonnes), en double précision : évite le tremblement aux forts zooms. */
export function multiply(a, b) {
  const o = new Float64Array(16)
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]
  return o
}

/** Repère local en mètres autour d'un point : x vers l'est, y vers le sud, z vers le haut. */
export function localFrame([lon, lat]) {
  const origin = MercatorCoordinate.fromLngLat([lon, lat], 0)
  const unit = origin.meterInMercatorCoordinateUnits()
  return {
    xy: (x, y) => [((x + 180) / 360 - origin.x) / unit, ((180 - (180 / Math.PI) * Math.log(Math.tan(Math.PI / 4 + (y * Math.PI) / 360))) / 360 - origin.y) / unit],
    lngLat: (x, y) => new MercatorCoordinate(origin.x + x * unit, origin.y + y * unit).toLngLat(),
    /** Coordonnées d'une tuile (zoom z) dans ce repère. */
    tile: (x, y, z) => [(x / 2 ** z - origin.x) / unit, (y / 2 ** z - origin.y) / unit, 1 / 2 ** z / unit],
    matrix: (main) => multiply(main, [unit, 0, 0, 0, 0, unit, 0, 0, 0, 0, unit, 0, origin.x, origin.y, 0, 1]),
  }
}
