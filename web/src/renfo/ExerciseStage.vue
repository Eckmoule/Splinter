<script setup>
// Vue 3D d'un exercice : le mannequin répète le mouvement, la consigne de la phase en cours s'affiche dessous.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { mannequinScene } from '../scenes/mannequin'
import { moveFor } from '../scenes/moves'
import Icon from '../ui/Icon.vue'
import Segmented from '../ui/Segmented.vue'

// loaded : la charge de la semaine est en kg (le mouvement montre alors sa variante chargée, s'il en a une)
const props = defineProps({ exercise: String, loaded: Boolean })
const el = ref(null)
const cue = ref('')
const speed = ref(1)
const playing = ref(true)
const animated = computed(() => !!moveFor(props.exercise))
const speeds = [{ id: 0.5, label: '×0,5' }, { id: 1, label: '×1' }]
let scene = null

onMounted(() => {
  scene = mannequinScene(el.value, { onCue: (t) => (cue.value = t) })
  scene.setMove(props.exercise, { loaded: props.loaded })
})
onBeforeUnmount(() => scene?.dispose())
watch(() => [props.exercise, props.loaded], ([id, loaded]) => { cue.value = ''; scene?.setMove(id, { loaded }) })
watch(speed, (k) => scene?.setSpeed(k))
watch(playing, (on) => scene?.setPlaying(on))
</script>

<template>
  <div class="stage">
    <div ref="el" class="canvas" role="img" :aria-label="animated ? `Mannequin qui montre l'exercice${cue ? ` : ${cue}` : ''}` : 'Pas encore d\'animation pour cet exercice'" />
    <div v-if="!animated" class="none">
      <Icon name="kb" :size="40" />
      <p>Animation à venir pour cet exercice</p>
      <small class="faint">Les étapes à côté décrivent le mouvement.</small>
    </div>
    <template v-else>
      <Transition name="cue" mode="out-in"><p v-if="cue" :key="cue" class="cue">{{ cue }}</p></Transition>
      <div class="ctl">
        <button type="button" class="btn round" :aria-label="playing ? 'Mettre en pause' : 'Reprendre'" @click="playing = !playing"><Icon :name="playing ? 'pause' : 'play'" :size="16" /></button>
        <Segmented v-model="speed" :options="speeds" label="Vitesse de l'animation" />
        <button type="button" class="btn round" aria-label="Revenir à la vue de départ" title="Vue de départ (ou double-clic)" @click="scene?.resetView()"><Icon name="refresh" :size="16" /></button>
      </div>
      <p class="hint small faint">Glisse pour tourner autour</p>
    </template>
  </div>
</template>

<style scoped>
.stage { position: relative; width: 100%; height: 100%; min-height: 260px; overflow: hidden; }
.canvas { position: absolute; inset: 0; touch-action: pan-y; cursor: grab; }
.canvas:active { cursor: grabbing; }
.none { position: absolute; inset: 0; display: grid; place-content: center; justify-items: center; gap: 8px; text-align: center; color: var(--ink-2); padding: 20px; }
.none svg { color: var(--accent); filter: drop-shadow(0 0 12px var(--accent)); }
.cue { position: absolute; left: 50%; bottom: 66px; transform: translateX(-50%); max-width: min(92%, 560px); text-align: center; padding: 8px 16px; border-radius: 999px;
  background: rgba(4, 10, 18, 0.78); border: 1px solid var(--line-2); font-size: 15px; backdrop-filter: blur(6px); box-shadow: 0 10px 30px -10px #000; pointer-events: none; }
.ctl { position: absolute; left: 50%; bottom: 14px; transform: translateX(-50%); display: flex; align-items: center; gap: 8px; }
.hint { position: absolute; right: 14px; top: 12px; pointer-events: none; }
.cue-enter-active, .cue-leave-active { transition: opacity 0.25s, transform 0.25s; }
.cue-enter-from, .cue-leave-to { opacity: 0; transform: translate(-50%, 6px); }
@media (max-width: 860px) {
  .cue { top: 10px; bottom: auto; font-size: 13px; padding: 5px 12px; border-radius: 12px; width: max-content; }
  .cue-enter-from, .cue-leave-to { transform: translate(-50%, -6px); }
  .hint { display: none; }
  .ctl { bottom: 10px; }
}
</style>
