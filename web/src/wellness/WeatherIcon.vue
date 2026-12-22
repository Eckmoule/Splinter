<script setup>
// Pictogramme de la météo intérieure, animé (soleil qui tourne, nuages qui dérivent, éclair qui claque).
// `code` : soleil, eclaircies, nuageux, orage ; `signal` : thermomètre (la sentinelle a vu plusieurs capteurs s'écarter).
defineProps({ code: String, signal: Boolean, size: { type: Number, default: 32 }, still: Boolean })
const CLOUD = 'M14.5 36h19a7.5 7.5 0 0 0 .6-15 10.5 10.5 0 0 0-20.2 2.6A6.2 6.2 0 0 0 14.5 36Z'
const RAYS = Array.from({ length: 8 }, (_, k) => k * 45)
const uid = `wx-sun-${Math.random().toString(36).slice(2, 8)}`
</script>

<template>
  <svg class="wx" :class="[code, { signal, still }]" :width="size" :height="size" viewBox="0 0 48 48" aria-hidden="true">
    <template v-if="signal">
      <g class="thermo">
        <path d="M20 9a4 4 0 0 1 8 0v18.5a8 8 0 1 1-8 0Z" fill="#101a2a" stroke="#ff8aa8" stroke-width="2" />
        <circle cx="24" cy="34" r="5" fill="#ff5c6c" />
        <rect class="mercury" x="22.2" y="14" width="3.6" height="18" rx="1.8" fill="#ff5c6c" />
        <path d="M31 12h4M31 17h3M31 22h4" stroke="#ff8aa8" stroke-width="1.6" stroke-linecap="round" />
      </g>
    </template>
    <template v-else-if="code === 'soleil'">
      <g class="rays"><path v-for="a in RAYS" :key="a" :transform="`rotate(${a} 24 24)`" d="M24 4.5v6" stroke="#ffd56a" stroke-width="2.6" stroke-linecap="round" /></g>
      <circle cx="24" cy="24" r="9.5" :fill="`url(#${uid})`" />
    </template>
    <template v-else-if="code === 'eclaircies'">
      <g class="peek">
        <g class="rays small"><path v-for="a in RAYS" :key="a" :transform="`rotate(${a} 30 17)`" d="M30 4.5v4.5" stroke="#ffd56a" stroke-width="2.2" stroke-linecap="round" /></g>
        <circle cx="30" cy="17" r="7.5" :fill="`url(#${uid})`" />
      </g>
      <path class="drift" :d="CLOUD" fill="#dfeaf8" transform="translate(-4 4)" />
    </template>
    <template v-else-if="code === 'nuageux'">
      <path class="drift slow" :d="CLOUD" fill="#7f93b3" transform="translate(5 -6) scale(.82)" />
      <path class="drift" :d="CLOUD" fill="#c3d2e6" transform="translate(-3 3)" />
    </template>
    <template v-else-if="code === 'orage'">
      <path :d="CLOUD" fill="#5d6c8c" transform="translate(0 -5)" />
      <path class="bolt" d="M25 27l-5 9h4.5l-2.5 8 8-11h-5l3-6Z" fill="#ffd56a" />
      <path class="rain" d="M15 35l-2 5M33 35l-2 5" stroke="#8fb7ff" stroke-width="2" stroke-linecap="round" />
    </template>
    <defs>
      <radialGradient :id="uid" cx="40%" cy="38%" r="70%"><stop offset="0" stop-color="#fff6cf" /><stop offset=".55" stop-color="#ffd56a" /><stop offset="1" stop-color="#ff9d4a" /></radialGradient>
    </defs>
  </svg>
</template>

<style scoped>
.wx { display: block; overflow: visible; }
.soleil, .eclaircies .peek { filter: drop-shadow(0 0 6px rgba(255, 213, 106, 0.55)); }
.rays { transform-origin: 24px 24px; animation: spin 18s linear infinite; }
.rays.small { transform-origin: 30px 17px; }
.drift { animation: drift 6s ease-in-out infinite alternate; }
.drift.slow { animation-duration: 9s; animation-direction: alternate-reverse; }
.bolt { animation: flash 3.2s ease-in-out infinite; filter: drop-shadow(0 0 5px #ffd56a); }
.rain { animation: rain 1.4s linear infinite; }
.thermo { filter: drop-shadow(0 0 6px rgba(255, 92, 108, 0.6)); }
.mercury { transform-origin: 24px 32px; animation: rise 2.4s ease-in-out infinite alternate; }
.still *, :global(.still) .wx * { animation: none !important; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes drift { from { translate: -1.5px 0; } to { translate: 1.5px 0; } }
@keyframes flash { 0%, 62%, 70%, 100% { opacity: 1; } 66% { opacity: 0.25; } }
@keyframes rain { from { translate: 0 -2px; opacity: 1; } to { translate: -1px 3px; opacity: 0.2; } }
@keyframes rise { from { transform: scaleY(0.8); } to { transform: scaleY(1); } }
</style>
