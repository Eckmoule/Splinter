// Style de carte maison : nuit profonde, relief en hologramme (courbes de niveau), routes et bâtiments en filigrane.
// Fonds : OpenFreeMap (OpenStreetMap) et relief Terrarium. Ces serveurs voient la zone affichée, jamais les tracés.
const TILES = 'https://tiles.openfreemap.org'
const RELIEF = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'
const REGULAR = ['Noto Sans Regular']
const BOLD = ['Noto Sans Bold']
const NAME = ['coalesce', ['get', 'name:fr'], ['get', 'name']]
const is = (...classes) => ['in', ['get', 'class'], ['literal', classes]]
const byZoom = (...stops) => ['interpolate', ['exponential', 1.4], ['zoom'], ...stops]

// zoom 12 : environ 30 m par point, la finesse réelle de ces données en France ; au-delà, des tuiles pour rien
const dem = () => ({ type: 'raster-dem', tiles: [RELIEF], encoding: 'terrarium', tileSize: 256, maxzoom: 12 })

/** Courbes de niveau : une fine bande lumineuse tous les `step` mètres, plus marquée une fois sur cinq. */
function contours(step = 50, top = 4600, tint = '86,190,255') {
  const out = ['interpolate', ['linear'], ['elevation'], -50, `rgba(${tint},0)`]
  for (let h = step; h <= top; h += step) {
    const major = h % (step * 5) === 0
    const half = major ? 2.2 : 1.4
    out.push(h - half, `rgba(${tint},0)`, h, `rgba(${tint},${major ? 0.55 : 0.26})`, h + half, `rgba(${tint},0)`)
  }
  return out
}

/** Altitudes en couleurs de chaleur, étalées sur la plage [bas, haut] de la zone affichée. */
export const ALTITUDE = ['rgb(36,30,132)', 'rgb(120,32,146)', 'rgb(198,48,84)', 'rgb(222,118,40)', 'rgb(240,200,104)']
export function heatRamp(low, high) {
  const at = (t) => low + t * Math.max(60, high - low)
  return ['interpolate', ['linear'], ['elevation'],
    at(-0.4), 'rgb(8,10,44)', ...ALTITUDE.flatMap((c, i) => [at(i / 4), c]), at(1.5), 'rgb(255,250,232)']
}

/** `quiet` : routes et libellés plus discrets, pour les cartes où les tracés doivent dominer. */
export function darkStyle({ quiet = false } = {}) {
  const road = quiet ? 0.5 : 0.85
  return {
    version: 8,
    glyphs: `${TILES}/fonts/{fontstack}/{range}.pbf`,
    sources: { base: { type: 'vector', url: `${TILES}/planet` }, ground: dem(), shade: dem() },
    layers: [
      { id: 'background', type: 'background', paint: { 'background-color': '#050b16' } },
      { id: 'wood', type: 'fill', source: 'base', 'source-layer': 'landcover', filter: is('wood', 'forest'), paint: { 'fill-color': '#0b2b30', 'fill-opacity': 0.5 } },
      { id: 'ice', type: 'fill', source: 'base', 'source-layer': 'landcover', filter: is('ice'), paint: { 'fill-color': '#a8d8ff', 'fill-opacity': 0.16 } },
      { id: 'town', type: 'fill', source: 'base', 'source-layer': 'landuse', filter: is('residential', 'commercial', 'industrial', 'retail'), paint: { 'fill-color': '#10243c', 'fill-opacity': 0.45 } },
      // deux couches identiques, affichées en alternance : voir colorAltitudes
      ...['heat-a', 'heat-b'].map((id) => ({ id, type: 'color-relief', source: 'shade', layout: { visibility: 'none' }, paint: { 'color-relief-opacity': 0.85, 'color-relief-color': heatRamp(150, 1500) } })),
      { id: 'relief', type: 'hillshade', source: 'shade', paint: { 'hillshade-exaggeration': 0.7, 'hillshade-shadow-color': '#00020a', 'hillshade-highlight-color': '#3a86ba', 'hillshade-accent-color': '#0a2740', 'hillshade-illumination-direction': 315 } },
      { id: 'contours', type: 'color-relief', source: 'shade', minzoom: 9, paint: { 'color-relief-opacity': quiet ? 0.6 : 0.9, 'color-relief-color': contours() } },
      { id: 'water', type: 'fill', source: 'base', 'source-layer': 'water', paint: { 'fill-color': '#06284a', 'fill-opacity': 0.85 } },
      { id: 'shore', type: 'line', source: 'base', 'source-layer': 'water', paint: { 'line-color': '#3aa7dc', 'line-opacity': 0.4, 'line-width': 0.8 } },
      { id: 'river', type: 'line', source: 'base', 'source-layer': 'waterway', paint: { 'line-color': '#1d75ab', 'line-opacity': 0.6, 'line-width': byZoom(9, 0.4, 14, 1.6, 17, 4) } },
      { id: 'path', type: 'line', source: 'base', 'source-layer': 'transportation', minzoom: 12.5, filter: is('path', 'track'), paint: { 'line-color': '#4f86a8', 'line-opacity': 0.5 * road, 'line-width': byZoom(12.5, 0.4, 16, 1.4), 'line-dasharray': [2, 2] } },
      { id: 'street', type: 'line', source: 'base', 'source-layer': 'transportation', minzoom: 11.5, filter: is('minor', 'service'), paint: { 'line-color': '#1e4260', 'line-opacity': road, 'line-width': byZoom(11.5, 0.3, 14, 1.1, 17, 6) } },
      { id: 'rail', type: 'line', source: 'base', 'source-layer': 'transportation', minzoom: 11, filter: is('rail'), paint: { 'line-color': '#34506a', 'line-opacity': 0.6 * road, 'line-width': byZoom(11, 0.4, 16, 1.6) } },
      { id: 'road', type: 'line', source: 'base', 'source-layer': 'transportation', minzoom: 8, filter: is('primary', 'secondary', 'tertiary'), layout: { 'line-cap': 'round' }, paint: { 'line-color': '#28587c', 'line-opacity': road, 'line-width': byZoom(8, 0.3, 12, 1, 15, 3, 18, 12) } },
      { id: 'highway', type: 'line', source: 'base', 'source-layer': 'transportation', minzoom: 6, filter: is('motorway', 'trunk'), layout: { 'line-cap': 'round' }, paint: { 'line-color': '#3a7ca8', 'line-opacity': road, 'line-width': byZoom(6, 0.4, 11, 1.4, 15, 4.5, 18, 16) } },
      { id: 'border', type: 'line', source: 'base', 'source-layer': 'boundary', filter: ['all', ['==', ['get', 'admin_level'], 2], ['!=', ['get', 'maritime'], 1]], paint: { 'line-color': '#6aa8d0', 'line-opacity': 0.4, 'line-width': 1, 'line-dasharray': [4, 3] } },
      { id: 'buildings', type: 'fill-extrusion', source: 'base', 'source-layer': 'building', minzoom: 13.2, paint: {
        'fill-extrusion-color': ['interpolate', ['linear'], ['coalesce', ['get', 'render_height'], 6], 0, '#0c2440', 18, '#12395e', 60, '#1c5f8f', 160, '#37a5d6'],
        'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 13.2, 0, 14.2, ['coalesce', ['get', 'render_height'], 6]],
        'fill-extrusion-base': ['interpolate', ['linear'], ['zoom'], 13.2, 0, 14.2, ['coalesce', ['get', 'render_min_height'], 0]], 'fill-extrusion-opacity': 0.78 } },
      { id: 'peaks', type: 'symbol', source: 'base', 'source-layer': 'mountain_peak', minzoom: 11, filter: ['all', ['has', 'name'], ['<=', ['get', 'rank'], 1]], layout: {
        'text-field': ['concat', '▲ ', NAME, ['case', ['has', 'ele'], ['concat', '\n', ['to-string', ['round', ['get', 'ele']]], ' m'], '']], 'text-font': REGULAR, 'text-size': 11, 'text-max-width': 9, 'symbol-sort-key': ['get', 'rank'] },
        paint: { 'text-color': '#9fc6df', 'text-halo-color': 'rgba(3,8,16,.9)', 'text-halo-width': 1.3, 'text-opacity': 0.7 } },
      { id: 'villages', type: 'symbol', source: 'base', 'source-layer': 'place', minzoom: 10.5, filter: is('village', 'suburb', 'hamlet'), layout: { 'text-field': NAME, 'text-font': REGULAR, 'text-size': byZoom(10.5, 10, 15, 14), 'text-max-width': 8, 'symbol-sort-key': ['get', 'rank'] }, paint: { 'text-color': '#8db3cc', 'text-halo-color': 'rgba(3,8,16,.9)', 'text-halo-width': 1.3, 'text-opacity': quiet ? 0.7 : 0.9 } },
      { id: 'towns', type: 'symbol', source: 'base', 'source-layer': 'place', minzoom: 5, filter: is('city', 'town'), layout: { 'text-field': NAME, 'text-font': BOLD, 'text-size': byZoom(5, 10, 12, 17), 'text-max-width': 8, 'symbol-sort-key': ['get', 'rank'] }, paint: { 'text-color': '#d3ebfb', 'text-halo-color': 'rgba(3,8,16,.92)', 'text-halo-width': 1.5 } },
    ],
    sky: { 'sky-color': '#03060c', 'horizon-color': '#0d2f4c', 'fog-color': '#050d18', 'fog-ground-blend': 0.62, 'horizon-fog-blend': 0.7, 'sky-horizon-blend': 0.55, 'atmosphere-blend': 0 },
    light: { anchor: 'viewport', color: '#bfe4ff', intensity: 0.35, position: [1.3, 210, 40] },
  }
}
