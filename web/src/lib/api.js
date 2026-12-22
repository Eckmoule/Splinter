// Données de l'API locale, gardées en mémoire le temps de la visite et rechargées après une synchro.
import { onMounted, ref, shallowReactive, watch } from 'vue'

/** Incrémenté quand les données ont changé (synchro, réglage) : les pages ouvertes se rechargent. */
export const dataVersion = ref(0)
const cache = shallowReactive(new Map())
export function refreshAll() {
  cache.clear()
  dataVersion.value++
}

export async function request(path, options = {}) {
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
