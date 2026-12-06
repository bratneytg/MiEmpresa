/**
 * Sesión: token de acceso en memoria (15 min) + token de renovación rotativo.
 *  - Web/Windows: el token de renovación se guarda solo si marcas «Recordarme».
 *  - Android: se guarda en el almacén seguro del sistema y solo se usa tras validar la huella.
 */
import { BiometricAuth } from '@aparajita/capacitor-biometric-auth'
import { SecureStorage } from '@aparajita/capacitor-secure-storage'
import { getServer, isNative } from './platform'

const RT_KEY = 'me.rt'
const BIO_FLAG = 'me.bio'
const USER_KEY = 'me.user'

let accessToken = null
let refreshToken = null
let refreshing = null
const listeners = new Set()

export const session = {
  get token() { return accessToken },
  get username() { return localStorage.getItem(USER_KEY) || '' },
  onChange(fn) { listeners.add(fn); return () => listeners.delete(fn) },
}
const emit = () => listeners.forEach((fn) => fn(!!accessToken))

async function post(path, body) {
  const res = await fetch(getServer() + path, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })
  let data = null
  try { data = await res.json() } catch { /* vacío */ }
  if (!res.ok) throw new Error(data?.detail || `Error ${res.status}`)
  return data
}

// ---------------------------------------------------------- almacenamiento
async function storeRefresh(rt, remember) {
  refreshToken = rt
  if (isNative) {
    if (bio.isEnabled()) await SecureStorage.set(RT_KEY, rt)
    return
  }
  localStorage.removeItem(RT_KEY); sessionStorage.removeItem(RT_KEY)
  const persist = remember ?? !!localStorage.getItem('me.remember')
  ;(persist ? localStorage : sessionStorage).setItem(RT_KEY, rt)
}

function readWebRefresh() {
  return localStorage.getItem(RT_KEY) || sessionStorage.getItem(RT_KEY)
}

async function clearStored() {
  refreshToken = null
  localStorage.removeItem(RT_KEY); sessionStorage.removeItem(RT_KEY)
  if (isNative) { try { await SecureStorage.remove(RT_KEY) } catch { /* nada */ } }
}

function apply(tokens, remember) {
  accessToken = tokens.access_token
  localStorage.setItem(USER_KEY, tokens.username || '')
  emit()
  return storeRefresh(tokens.refresh_token, remember)
}

// -------------------------------------------------------------- acciones
export async function login(username, password, { remember = false } = {}) {
  if (!isNative) { remember ? localStorage.setItem('me.remember', '1') : localStorage.removeItem('me.remember') }
  const device = isNative ? 'Android' : (window.miempresaDesktop ? 'Windows' : navigator.userAgent.slice(0, 80))
  const tokens = await post('/api/auth/login', { username, password, device })
  await apply(tokens, remember)
  return tokens
}

/** Renueva el token de acceso (una sola renovación a la vez para no invalidar la rotación). */
export function refresh() {
  if (refreshing) return refreshing
  refreshing = (async () => {
    const rt = isNative ? refreshToken : (readWebRefresh() || refreshToken)
    if (!rt) throw new Error('Sin sesión')
    const tokens = await post('/api/auth/refresh', { refresh_token: rt })
    await apply(tokens)
    return tokens
  })().finally(() => { refreshing = null })
  return refreshing
}

/** Web: intenta recuperar la sesión guardada al abrir la app. */
export async function restoreWebSession() {
  if (isNative || !readWebRefresh()) return false
  try { await refresh(); return true } catch { await clearStored(); return false }
}

export async function logout() {
  const rt = refreshToken || readWebRefresh()
  if (rt) { try { await post('/api/auth/logout', { refresh_token: rt }) } catch { /* nada */ } }
  accessToken = null
  await clearStored()
  if (isNative) localStorage.removeItem(BIO_FLAG)
  emit()
}

export function expire() {
  accessToken = null
  emit()
}

// ------------------------------------------------------------------ huella
export const bio = {
  isEnabled: () => isNative && localStorage.getItem(BIO_FLAG) === '1',

  async available() {
    if (!isNative) return false
    try { return (await BiometricAuth.checkBiometry()).isAvailable } catch { return false }
  },

  async prompt(reason) {
    await BiometricAuth.authenticate({
      reason, cancelTitle: 'Cancelar', androidTitle: 'MiEmpresa', androidSubtitle: reason,
      allowDeviceCredential: false, androidConfirmationRequired: false,
    })
  },

  /** Activa la huella: confirma con huella y guarda el token de renovación en el almacén seguro. */
  async enable() {
    await bio.prompt('Confirma tu huella para activarla')
    localStorage.setItem(BIO_FLAG, '1')
    if (refreshToken) await SecureStorage.set(RT_KEY, refreshToken)
  },

  async disable() {
    localStorage.removeItem(BIO_FLAG)
    try { await SecureStorage.remove(RT_KEY) } catch { /* nada */ }
  },

  /** Desbloquea con huella y renueva la sesión en el servidor. */
  async unlock() {
    await bio.prompt('Entra en MiEmpresa con tu huella')
    const rt = await SecureStorage.get(RT_KEY)
    if (!rt) throw new Error('No hay sesión guardada. Entra con usuario y contraseña.')
    refreshToken = String(rt)
    try {
      return await refresh()
    } catch (e) {
      await bio.disable()
      throw new Error('La sesión guardada ha caducado. Entra con usuario y contraseña.')
    }
  },
}
