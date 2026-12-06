// MiEmpresa para Windows: una ventana segura que abre tu servidor.
// La primera vez pide la dirección del servidor (p. ej. https://hub.tu-red.ts.net:10000).
const { app, BrowserWindow, Menu, ipcMain, shell, nativeTheme } = require('electron')
const fs = require('fs')
const path = require('path')

const CONFIG = () => path.join(app.getPath('userData'), 'config.json')
let win = null

function readConfig() {
  try { return JSON.parse(fs.readFileSync(CONFIG(), 'utf8')) } catch { return {} }
}
function writeConfig(cfg) {
  fs.mkdirSync(path.dirname(CONFIG()), { recursive: true })
  fs.writeFileSync(CONFIG(), JSON.stringify(cfg, null, 2))
}

function validServer(url) {
  try {
    const u = new URL(url)
    return u.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(u.hostname)
  } catch { return false }
}

function loadApp() {
  const { server } = readConfig()
  if (server && validServer(server)) win.loadURL(server)
  else win.loadFile(path.join(__dirname, 'setup.html'))
}

function createWindow() {
  nativeTheme.themeSource = 'dark'
  win = new BrowserWindow({
    width: 1380, height: 900, minWidth: 380, minHeight: 600,
    backgroundColor: '#070b1a', title: 'MiEmpresa', autoHideMenuBar: true,
    icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true, nodeIntegration: false, sandbox: true, webviewTag: false, spellcheck: false,
    },
  })

  // Solo se navega dentro del servidor configurado; los enlaces externos se abren en el navegador.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url)
    return { action: 'deny' }
  })
  win.webContents.on('will-navigate', (e, url) => {
    const { server } = readConfig()
    const allowed = url.startsWith('file://') || (server && new URL(url).origin === new URL(server).origin)
    if (!allowed) { e.preventDefault(); if (/^https:\/\//.test(url)) shell.openExternal(url) }
  })
  win.webContents.session.setPermissionRequestHandler((_wc, _perm, cb) => cb(false))
  win.webContents.on('did-fail-load', (_e, code, desc, url) => {
    if (code === -3) return // navegación cancelada
    win.loadFile(path.join(__dirname, 'setup.html'), { query: { error: `No se pudo abrir ${url} (${desc})` } })
  })

  Menu.setApplicationMenu(Menu.buildFromTemplate([
    {
      label: 'MiEmpresa',
      submenu: [
        { label: 'Recargar', accelerator: 'F5', click: () => loadApp() },
        { label: 'Cambiar servidor…', click: () => win.loadFile(path.join(__dirname, 'setup.html')) },
        { type: 'separator' },
        { role: 'zoomIn', label: 'Ampliar' }, { role: 'zoomOut', label: 'Reducir' }, { role: 'resetZoom', label: 'Tamaño normal' },
        { role: 'togglefullscreen', label: 'Pantalla completa' },
        { type: 'separator' },
        { role: 'quit', label: 'Salir' },
      ],
    },
  ]))
  loadApp()
}

ipcMain.handle('get-server', () => readConfig().server || '')
ipcMain.handle('set-server', (_e, url) => {
  const clean = String(url || '').trim().replace(/\/+$/, '')
  if (!validServer(clean)) return { ok: false, error: 'La dirección debe empezar por https://' }
  writeConfig({ ...readConfig(), server: clean })
  loadApp()
  return { ok: true }
})
ipcMain.handle('open-setup', () => win.loadFile(path.join(__dirname, 'setup.html')))

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } })
  app.whenReady().then(createWindow)
  app.on('window-all-closed', () => app.quit())
}
