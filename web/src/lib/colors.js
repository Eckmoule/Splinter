// Rampes de couleurs en RGB, sans dépendance : cartes, profils, calendriers.

const parse = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))

/** Dégradé continu : t de 0 à 1 -> [r, g, b]. */
export function ramp(stops) {
  const c = stops.map(parse)
  return (t) => {
    const x = Math.max(0, Math.min(1, t)) * (c.length - 1)
    const i = Math.min(c.length - 2, Math.floor(x))
    return c[i].map((v, k) => Math.round(v + (c[i + 1][k] - v) * (x - i)))
  }
}
export const css = ([r, g, b], a = 1) => (a === 1 ? `rgb(${r},${g},${b})` : `rgba(${r},${g},${b},${a})`)
export const gradient = (stops, angle = 90) => `linear-gradient(${angle}deg, ${stops.join(', ')})`

/** Intensité, du froid au brûlant : luminosité croissante, donc lisible même sans distinguer les teintes. */
export const THERMAL = ['#4b3bff', '#d238c8', '#ff7a3c', '#ffe45c', '#fff8d6']
/** Pente : descente en bleu, plat éteint, montée en rouge. */
export const SLOPE = ['#28e0ff', '#2f86e0', '#61758f', '#ff8a3c', '#ff2e55']
/** Altitude : de la vallée aux sommets. */
export const HEIGHT = ['#1f6bff', '#22c7e8', '#3df0a4', '#d8ff5c', '#fffbe0']
