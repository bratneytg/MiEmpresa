import { Capacitor } from '@capacitor/core'

export const isNative = Capacitor.isNativePlatform()
export const isAndroid = Capacitor.getPlatform() === 'android'
export const isDesktopApp = typeof window !== 'undefined' && !!window.miempresaDesktop

const SERVER_KEY = 'me.server'

/** En la web y en Windows la app se sirve desde el propio servidor: URL relativa. En Android hay que indicarla. */
export function getServer() {
  if (!isNative) return ''
  return localStorage.getItem(SERVER_KEY) || import.meta.env.VITE_DEFAULT_SERVER || ''
}

export function setServer(url) {
  localStorage.setItem(SERVER_KEY, url.trim().replace(/\/+$/, ''))
}

export function needsServerSetup() {
  return isNative && !getServer()
}
