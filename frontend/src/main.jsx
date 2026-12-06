import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { isNative } from './lib/platform'
import './styles.css'

if (isNative) {
  import('@capacitor/status-bar').then(({ StatusBar, Style }) => {
    StatusBar.setStyle({ style: Style.Dark }).catch(() => {})
    StatusBar.setBackgroundColor({ color: '#070b1a' }).catch(() => {})
  })
}

createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>)
