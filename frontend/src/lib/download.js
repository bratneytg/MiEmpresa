import { api } from './api'
import { getServer, isNative } from './platform'

/** Descarga un archivo de un entregable con un enlace firmado de 10 minutos (funciona también en Android). */
export async function downloadFile(deliverableId, name) {
  const { url } = await api.post(`/api/deliverables/${deliverableId}/files/${encodeURIComponent(name)}/link`)
  const full = getServer() + url
  if (isNative) {
    const { Browser } = await import('@capacitor/browser')
    await Browser.open({ url: new URL(full, window.location.href).href })
  } else {
    const a = document.createElement('a')
    a.href = full
    a.download = name
    document.body.appendChild(a)
    a.click()
    a.remove()
  }
}

export async function openExternal(url) {
  if (isNative) {
    const { Browser } = await import('@capacitor/browser')
    await Browser.open({ url })
  } else {
    window.open(url, '_blank', 'noopener')
  }
}
