// Formats français. Tout nombre affiché passe par ces fonctions ; leurs espaces sont insécables.

export const MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
export const MONTHS_LONG = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
export const DAYS = ['dim.', 'lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.']

const formats = new Map()
/** 1234.5 -> « 1 235 » (ou « 1 234,5 » avec digits = 1) */
export function num(v, digits = 0) {
  if (v == null || Number.isNaN(v)) return '–'
  if (!formats.has(digits)) {
    formats.set(digits, new Intl.NumberFormat('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0, useGrouping: 'always' }))
  }
  return formats.get(digits).format(v).replace('-', '−')
}
/** Nombre avec un nombre fixe de décimales : « 1,10 » */
export const fixed = (v, digits) => (v == null ? '–' : v.toLocaleString('fr-FR', { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace('-', '−'))
/** 9426645 -> « 9,4 M », 205116 -> « 205 k » */
export const compact = (v) => (v == null ? '–' : v >= 1e6 ? `${num(v / 1e6, 1)} M` : v >= 1e4 ? `${num(v / 1e3)} k` : num(v))
export const signed = (v, digits = 0) => (v == null ? '–' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${num(Math.abs(v), digits)}`)
export const plural = (n, one, many = `${one}s`) => `${num(n)} ${Math.abs(n) >= 2 ? many : one}`

/** secondes -> « 7 h 05 » ou « 42 min » */
export function duration(s) {
  if (s == null) return '–'
  const m = Math.round(s / 60)
  return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}` : `${m} min`
}
/** secondes -> « 1:57:05 » ou « 26:03 » */
export function clock(s) {
  if (s == null) return '–'
  const t = Math.round(s)
  const [h, m, r] = [Math.floor(t / 3600), Math.floor((t % 3600) / 60), t % 60]
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}` : `${m}:${String(r).padStart(2, '0')}`
}
/** secondes par km -> « 5:42 » */
export const pace = (s) => (s ? clock(s) : '–')
/** minutes depuis minuit (négatives la veille) -> « 23 h 45 » */
export function hour(min) {
  if (min == null) return '–'
  const m = ((Math.round(min) % 1440) + 1440) % 1440
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`
}

export const toDate = (iso) => new Date(`${iso.slice(0, 10)}T12:00:00`) // midi : pas de piège d'heure d'été
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export function addDays(iso, n) {
  const d = toDate(iso)
  d.setDate(d.getDate() + n)
  return isoDay(d)
}
export const daysBetween = (a, b) => Math.round((toDate(b) - toDate(a)) / 86400000)
/** « 14 juin 2026 » */
export const day = (iso) => { const d = toDate(iso); return `${d.getDate()} ${MONTHS_LONG[d.getMonth()]} ${d.getFullYear()}` }
/** « 14 juin » */
export const dayShort = (iso) => { const d = toDate(iso); return `${d.getDate()} ${MONTHS[d.getMonth()]}` }
/** « 14 juin 26 » */
export const dayCompact = (iso) => { const d = toDate(iso); return `${d.getDate()} ${MONTHS[d.getMonth()]} ${String(d.getFullYear()).slice(2)}` }
/** « juin 2026 » */
export const month = (iso) => { const [y, m] = iso.split('-'); return `${MONTHS_LONG[m - 1]} ${y}` }
/** « aujourd'hui à 8 h 31 », « hier à 22 h 05 », « le 3 déc. à 9 h 10 » */
export function when(iso) {
  if (!iso) return '–'
  const d = new Date(iso)
  const hm = `${d.getHours()} h ${String(d.getMinutes()).padStart(2, '0')}`
  if (d.toDateString() === new Date().toDateString()) return `aujourd'hui à ${hm}`
  if (d.toDateString() === new Date(Date.now() - 86400000).toDateString()) return `hier à ${hm}`
  return `le ${d.getDate()} ${MONTHS[d.getMonth()]} à ${hm}`
}
/** Minuscule en tête, pour enchaîner dans une phrase ; les sigles (FC, HRV) restent tels quels. */
export const uncap = (s) => (/^\p{Lu}\p{Ll}/u.test(s) ? s.charAt(0).toLowerCase() + s.slice(1) : s)
export const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : '')
