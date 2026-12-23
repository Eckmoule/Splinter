// Données de l'API locale, gardées en mémoire le temps de la visite et rechargées après une synchro.
import { onMounted, ref, shallowReactive, watch } from 'vue'

/** Incrémenté quand les données ont changé (synchro, réglage) : les pages ouvertes se rechargent. */
export const dataVersion = ref(0)
const cache = shallowReactive(new Map())
export function refreshAll() {
  cache.clear()
  dataVersion.value++
}

/** Copie en lecture seule publiée pour le téléphone (splinter.mobile) : date de la copie, sinon null. */
export const snapshot = document.querySelector('meta[name="splinter-snapshot"]')?.content || null

export async function request(path, options = {}) {
  if (snapshot) {
    if (options.method && options.method !== 'GET') throw Object.assign(new Error('Version en lecture seule : fais-le sur le PC'), { status: 405 })
    const res = await fetch(`/api/${path}.json`).catch(() => { throw new Error('Pas de connexion') })
    if (!res.ok) throw Object.assign(new Error(res.status === 404 ? 'absent de la copie' : `HTTP ${res.status}`), { status: res.status })
    return res.json()
  }
  const res = await fetch(`/api/${path}`, {
    ...options,
    headers: options.body ? { 'Content-Type': 'application/json' } : undefined,
    body: options.body ? JSON.stringify(options.body) : undefined,
  }).catch(() => { throw new Error('Splinter ne répond plus : relance-le avec son icône, sur le PC') })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try { detail = (await res.json()).detail ?? detail } catch { /* réponse sans détail */ }
    throw Object.assign(new Error(typeof detail === 'string' ? detail : `HTTP ${res.status}`), { status: res.status })
  }
  return res.json()
}

export async function load(path) {
  if (cache.has(path)) return cache.get(path)
  const pending = request(path)
  cache.set(path, pending)
  try {
    const data = await pending
    cache.set(path, data)
    return data
  } catch (e) {
    cache.delete(path)
    throw e
  }
}

/** Données d'une page : { data, error, reload }. */
export function usePage(path) {
  const data = ref(cache.get(path) instanceof Promise ? null : cache.get(path) ?? null)
  const error = ref('')
  async function reload() {
    try {
      data.value = await load(path)
      error.value = ''
    } catch (e) {
      error.value = e.status ? `Impossible de charger les données (${e.message}).` : `${e.message}.`
    }
  }
  onMounted(reload)
  watch(dataVersion, reload)
  return { data, error, reload }
}
