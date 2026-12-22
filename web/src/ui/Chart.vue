<script setup>
// Graphique ECharts : `option` est recalculée quand les données changent ; l'animation démarre à l'écran.
import { BarChart, CustomChart, EffectScatterChart, HeatmapChart, LineChart, ScatterChart } from 'echarts/charts'
import { CalendarComponent, DataZoomComponent, GraphicComponent, GridComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TooltipComponent, VisualMapComponent } from 'echarts/components'
import * as echarts from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onceVisible, still } from '../lib/motion'

echarts.use([BarChart, CustomChart, EffectScatterChart, HeatmapChart, LineChart, ScatterChart, CalendarComponent, DataZoomComponent, GraphicComponent,
  GridComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TooltipComponent, VisualMapComponent, CanvasRenderer])

const props = defineProps({ option: Object, height: { type: Number, default: 260 }, fill: Boolean, label: String }) // fill : `height` devient un minimum
const emit = defineEmits(['ready', 'pick'])
const el = ref(null)
let chart = null
let stop = () => {}
const render = () => chart && props.option && chart.setOption({ ...props.option, animation: !still.value }, true)

onMounted(() => {
  const unwatch = onceVisible(el.value, () => {
    chart = echarts.init(el.value, null, { renderer: 'canvas' })
    render()
    chart.on('click', (p) => emit('pick', p))
    emit('ready', chart)
    const ro = new ResizeObserver(() => chart.resize())
    ro.observe(el.value)
    stop = () => ro.disconnect()
  }, 0.05)
  stop = unwatch
})
onBeforeUnmount(() => { stop(); chart?.dispose() })
watch(() => props.option, render)
watch(still, render)
</script>

<template><div ref="el" role="img" :aria-label="label" :style="fill ? { flex: `1 1 ${height}px`, minHeight: `${height}px`, width: '100%' } : { height: `${height}px`, width: '100%' }" /></template>
