<script setup>
// Accès depuis le téléphone : un bouton pour l'ouvrir, un QR code à scanner une seule fois (réservé à ce PC).
import { renderSVG } from 'uqr'
import { computed, onMounted, ref } from 'vue'
import { request } from '../lib/api'
import Icon from '../ui/Icon.vue'
import Modal from '../ui/Modal.vue'

defineEmits(['close'])
const lan = ref(null)
const error = ref('')
const asking = ref(false) // Windows affiche sa demande d'autorisation
async function load(options) {
  try { lan.value = await request('lan', options); error.value = '' } catch (e) { error.value = e.status === 403 ? 'Ce réglage se fait depuis le PC.' : e.message }
}
async function set(enabled) {
  asking.value = enabled
  await load({ method: 'POST', body: { enabled } })
  asking.value = false
}
onMounted(() => load())
const qr = computed(() => (lan.value?.url ? `data:image/svg+xml;utf8,${encodeURIComponent(renderSVG(lan.value.url, { border: 2 }))}` : null))
</script>

<template>
  <Modal title="Splinter sur ton téléphone" @close="$emit('close')">
    <template v-if="lan?.enabled">
      <div class="two">
        <img v-if="qr" :src="qr" alt="QR code à scanner avec ton téléphone" width="220" height="220" />
        <p v-else class="watch">Ce PC n'est connecté à aucun réseau local.</p>
        <ol>
          <li>Connecte ton téléphone au même Wi-Fi que ce PC.</li>
          <li>Scanne ce code avec l'appareil photo.</li>
          <li>Ajoute la page à ton écran d'accueil pour la retrouver d'un geste.</li>
        </ol>
      </div>
      <p class="small muted">Ce code ouvre toutes tes données : ne le partage pas. <span v-if="lan.address" class="num">Adresse : {{ lan.address }}:{{ lan.port }}</span></p>
      <div class="foot"><button type="button" class="btn" @click="set(false)">Couper l'accès</button><span class="small faint">Tous les téléphones seront déconnectés.</span></div>
    </template>
    <template v-else-if="lan">
      <p>Retrouve ton dashboard sur ton téléphone, chez toi, quand ce PC est allumé.</p>
      <ul>
        <li><Icon name="cible" :size="19" /><span>Seuls les téléphones qui ont scanné ton QR code peuvent entrer.</span></li>
        <li><Icon name="territoire" :size="19" /><span>Rien ne passe par Internet : la connexion reste sur ton réseau. Windows te demandera ton accord pour l'ouvrir.</span></li>
        <li><Icon name="temps" :size="19" /><span>Splinter démarrera avec ta session, sans fenêtre, pour rester joignable.</span></li>
      </ul>
      <div class="foot">
        <button type="button" class="btn primary" :disabled="asking" @click="set(true)">{{ asking ? 'En attente de ton accord…' : "Autoriser l'accès" }}</button>
        <span v-if="asking" class="small muted">Réponds « Oui » à la demande de Windows. Rien à l'écran ? Regarde la barre des tâches.</span>
      </div>
    </template>
    <p v-if="error" class="watch" role="alert">{{ error }}</p>
  </Modal>
</template>

<style scoped>
.two { display: flex; gap: 24px; align-items: center; flex-wrap: wrap; }
img { border-radius: 14px; background: #fff; padding: 6px; }
ol { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 12px; flex: 1; min-width: 200px; color: var(--ink-2); }
ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; color: var(--ink-2); } ul li { display: grid; grid-template-columns: 24px 1fr; gap: 12px; align-items: start; } ul svg { color: var(--accent); margin-top: 2px; }
.foot { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; } .foot .small { flex: 1; min-width: 200px; }
</style>
