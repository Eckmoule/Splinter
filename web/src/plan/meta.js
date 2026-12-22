// Vocabulaire commun des panneaux du plan : types de séance, statuts, dates et durées.
import { MONTHS, MONTHS_LONG, pace, toDate } from '../lib/format'

export const TYPES = {
  renfo: { icon: 'kb', color: '#a488ff' },
  facile: { icon: 'pas', color: '#35f0b8' },
  qualite: { icon: 'eclair', color: '#ffa04a' },
  longue: { icon: 'route', color: '#4c9dff' },
  test: { icon: 'cible', color: '#ffd56a' },
  course: { icon: 'depart', color: '#ff6aa2' },
  repos: { icon: 'lune', color: '#7893a8' },
  autre: { icon: 'zap', color: '#7893a8' },
}
export const typeOf = (t) => TYPES[t] ?? TYPES.autre
export const KIND_COLORS = { normal: '#4c9dff', light: '#35f0b8', peak: '#ffa04a' }
export const TYPE_NAMES = { renfo: 'Renfo', facile: 'Facile', qualite: 'Qualité', longue: 'Sortie longue', test: 'Test', course: 'Course', autre: 'Autre' }

const DAY_LONG = { lun: 'lundi', mar: 'mardi', mer: 'mercredi', jeu: 'jeudi', ven: 'vendredi', sam: 'samedi', dim: 'dimanche', we: 'week-end' }
const WEEKDAY = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi']

/** 45 -> « 45 min », 100 -> « 1h40 ». */
export const mins = (m) => (m == null ? '–' : m >= 60 ? `${Math.floor(m / 60)}h${String(Math.round(m % 60)).padStart(2, '0')}` : `${Math.round(m)} min`)

/** « 2 – 8 juin », « 30 juin – 6 juil. » */
export function range(a, b) {
  const [x, y] = [toDate(a), toDate(b)]
  return x.getMonth() === y.getMonth() ? `${x.getDate()} – ${y.getDate()} ${MONTHS[y.getMonth()]}` : `${x.getDate()} ${MONTHS[x.getMonth()]} – ${y.getDate()} ${MONTHS[y.getMonth()]}`
}
/** « mercredi 11 juin » */
export const longDay = (iso) => { const d = toDate(iso); return `${WEEKDAY[d.getDay()]} ${d.getDate()} ${MONTHS_LONG[d.getMonth()]}` }
/** « mer. 11 juin » */
export const shortDay = (iso) => { const d = toDate(iso); return `${WEEKDAY[d.getDay()].slice(0, 3)}. ${d.getDate()} ${MONTHS[d.getMonth()]}` }

/** Quand faire la séance : jour précis, week-end, ou dans la semaine. */
export function when(x) {
  if (x.flex) return 'Dans la semaine'
  if (x.day === 'we') return `Week-end, ${range(x.window[0], x.window[1])}`
  return shortDay(x.date)
}
export const dayName = (d) => DAY_LONG[d] ?? d

/** Libellé du statut d'une séance, selon le jour. */
export function statusText(x, today) {
  if (x.status === 'done') return x.type === 'repos' ? 'Respecté' : 'Faite'
  if (x.status === 'missed') return x.type === 'repos' ? 'Pas respecté' : 'Non faite'
  if (x.status === 'skipped') return 'Pas faite'
  if (x.status === 'open') return x.flex ? 'Cette semaine' : x.day === 'we' && x.window[0] !== today ? 'Ce week-end' : "Aujourd'hui"
  return 'À venir'
}

/** Résumé d'une activité : « jeu. 52 min · 7,9 km · 6:35/km · FC 138 ». */
export function actLine(a) {
  const bits = [`${a.weekday}.`, mins(a.minutes)]
  if (a.km) bits.push(`${a.km.toLocaleString('fr-FR')} km`)
  if (a.pace) bits.push(`${pace(a.pace)}/km`)
  if (a.hr) bits.push(`FC ${a.hr}`)
  if (a.d_plus >= 30) bits.push(`D+ ${a.d_plus} m`)
  return bits.join(' · ')
}
/** Toutes les activités d'une semaine (rapprochées ou non), par date. */
export function weekActivities(week) {
  const all = [...week.sessions.map((x) => x.activity), ...week.extras.map((e) => e.activity)].filter(Boolean)
  return [...new Map(all.map((a) => [a.id, a])).values()].sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time))
}
