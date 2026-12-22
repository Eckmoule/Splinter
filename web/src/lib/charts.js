// Style lumineux commun des graphiques ECharts : axes discrets, courbes brillantes, infobulles maison.
import { day, MONTHS, num } from './format'

export const C = {
  ink: '#eef8ff', ink2: '#a9c0d2', ink3: '#7893a8', grid: 'rgba(126,203,255,.08)', axis: 'rgba(126,203,255,.2)',
  cyan: '#35d7ff', mint: '#35f0b8', blue: '#4c9dff', violet: '#a488ff', rose: '#ff6aa2', orange: '#ffa04a', gold: '#ffd56a',
  ok: '#3df0a4', warn: '#ffc857', bad: '#ff5c6c', lime: '#b8f34a',
}
export const FONT = "'Saira Variable', 'Segoe UI', sans-serif"
export const alpha = (hex, a) => `${hex}${Math.round(a * 255).toString(16).padStart(2, '0')}`

export const fade = (color, top = 0.35, bottom = 0) => ({
  type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: alpha(color, top) }, { offset: 1, color: alpha(color, bottom) }],
})
export const along = (from, to) => ({ type: 'linear', x: 0, y: 0, x2: 1, y2: 0, colorStops: [{ offset: 0, color: from }, { offset: 1, color: to }] })

export const base = (extra = {}) => ({
  textStyle: { fontFamily: FONT, color: C.ink2, fontSize: 12 },
  animationDuration: 1100, animationEasing: 'cubicOut', animationDurationUpdate: 500,
  grid: { left: 6, right: 14, top: 18, bottom: 4, containLabel: true },
  ...extra,
})

export const row = (color, name, value) =>
  `<div style="display:flex;justify-content:space-between;gap:22px;align-items:center"><span><i style="display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px;background:${color};box-shadow:0 0 8px ${color}"></i>${name}</span><b style="color:${C.ink}">${value}</b></div>`
export const bubble = (title, body) => `<div style="color:${C.ink3};font-size:12px;margin-bottom:5px">${title}</div>${body}`
export const tooltip = (formatter, extra = {}) => ({
  trigger: 'axis', confine: true, formatter, backgroundColor: 'rgba(8,16,28,.96)', borderColor: 'rgba(126,220,255,.34)', borderWidth: 1, padding: [10, 13],
  textStyle: { color: C.ink2, fontFamily: FONT, fontSize: 13 }, extraCssText: 'border-radius:12px;box-shadow:0 18px 50px -12px #000;',
  axisPointer: { type: 'line', lineStyle: { color: 'rgba(126,220,255,.5)', type: 'solid', width: 1 } }, ...extra,
})

export const yAxis = (format = (v) => num(v), extra = {}) => ({
  type: 'value', axisLabel: { color: C.ink3, formatter: format }, splitLine: { lineStyle: { color: C.grid } }, axisLine: { show: false }, axisTick: { show: false }, ...extra,
})
const DAY = 86400000
/** Axe de dates : mois (année en janvier) ou jours selon la durée affichée. */
export const timeAxis = (spanDays = 800, extra = {}) => ({
  type: 'time', axisLine: { lineStyle: { color: C.axis } }, axisTick: { show: false }, splitLine: { show: false },
  minInterval: spanDays > 400 ? 60 * DAY : spanDays > 120 ? 28 * DAY : DAY,
  axisLabel: {
    color: C.ink3, hideOverlap: true,
    formatter: (v) => {
      const d = new Date(v)
      if (spanDays <= 120) return `${d.getDate()} ${MONTHS[d.getMonth()]}`
      return d.getMonth() === 0 ? `{y|${d.getFullYear()}}` : MONTHS[d.getMonth()]
    },
    rich: { y: { color: C.ink, fontWeight: 600, fontSize: 13 } },
  },
  ...extra,
})

/** Courbe brillante, avec un point qui pulse sur la dernière valeur si `pulse`. */
export function glow(name, data, color, { area = 0, width = 2.5, smooth = 0.25, pulse = false, to, z = 3, ...extra } = {}) {
  const series = [{
    name, type: 'line', data, showSymbol: false, smooth, z, connectNulls: false, color,
    lineStyle: { width, color: to ? along(color, to) : color, shadowColor: color, shadowBlur: 12 },
    ...(area ? { areaStyle: { color: fade(to ?? color, area) } } : {}), emphasis: { disabled: true }, ...extra,
  }]
  const last = data.findLast((d) => (Array.isArray(d) ? d[1] : d) != null)
  if (pulse && last) {
    series.push({ name: `_${name}`, type: 'effectScatter', data: [last], symbolSize: 8, z: z + 1, silent: true, color: to ?? color,
      rippleEffect: { scale: 4, brushType: 'stroke', period: 3 }, itemStyle: { shadowBlur: 14, shadowColor: to ?? color },
      xAxisIndex: extra.xAxisIndex ?? 0, yAxisIndex: extra.yAxisIndex ?? 0 })
  }
  return series
}
/** Infobulle par date ; les séries dont le nom commence par « _ » sont ignorées. */
export const dateTip = (format) => tooltip((items) => {
  const shown = items.filter((i) => !i.seriesName.startsWith('_') && (Array.isArray(i.value) ? i.value[1] : i.value) != null)
  if (!shown.length) return ''
  const iso = Array.isArray(shown[0].value) ? shown[0].value[0] : shown[0].axisValue
  return bubble(day(String(iso)), shown.map((i) => row(i.color?.colorStops?.[1]?.color ?? i.color, i.seriesName, format(Array.isArray(i.value) ? i.value[1] : i.value, i.seriesName, i))).join(''))
})
