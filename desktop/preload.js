const { contextBridge, ipcRenderer } = require('electron')

// Lo mínimo para la pantalla de configuración; la web solo lo usa para saber que está en Windows.
contextBridge.exposeInMainWorld('miempresaDesktop', {
  platform: 'windows',
  getServer: () => ipcRenderer.invoke('get-server'),
  setServer: (url) => ipcRenderer.invoke('set-server', url),
  openSetup: () => ipcRenderer.invoke('open-setup'),
})
