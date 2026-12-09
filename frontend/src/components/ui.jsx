import { AnimatePresence, motion } from 'framer-motion'
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { STATUS } from '../lib/format'

const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((text, kind = 'info') => {
    const id = Math.random()
    setItems((x) => [...x, { id, text, kind }])
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 4200)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toast-wrap">
        <AnimatePresence>
          {items.map((t) => (
            <motion.div key={t.id} className={`toast ${t.kind}`} initial={{ opacity: 0, y: -12, scale: .96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, x: 40 }}>
              {t.text}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastCtx.Provider>
  )
}

export function Modal({ open, onClose, title, children, width }) {
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose?.()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  // Portal al body: así ninguna tarjeta animada (con transform) puede recortar o tapar la ventana
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div className="modal-back" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
          onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
          <motion.div className="modal" style={width ? { width: `min(${width}px, 100%)` } : undefined}
            initial={{ y: 30, scale: .97, opacity: 0 }} animate={{ y: 0, scale: 1, opacity: 1 }} exit={{ y: 20, opacity: 0 }}>
            {title && <h2>{title}</h2>}
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  )
}

export function StatusBadge({ status }) {
  const s = STATUS[status] || { label: status, color: '#94a3b8' }
  return (
    <span className="tag" style={{ color: s.color, background: s.color + '22', border: `1px solid ${s.color}55` }}>
      {status === 'running' && <span className="busy-dot" style={{ display: 'inline-block', marginRight: 6, width: 7, height: 7 }} />}
      {s.label}
    </span>
  )
}

export function Switch({ on, onChange, disabled }) {
  return <button type="button" className={`switch ${on ? 'on' : ''}`} disabled={disabled} onClick={() => onChange(!on)} aria-pressed={on} />
}

export function Field({ label, children, hint }) {
  return (
    <label className="field">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="small faint" style={{ marginTop: 5 }}>{hint}</span>}
    </label>
  )
}

export function Md({ children }) {
  return <div className="md"><ReactMarkdown remarkPlugins={[remarkGfm]}>{children || ''}</ReactMarkdown></div>
}

export function Ring({ value = 0, size = 64, stroke = 7, color = '#22d3ee', label, children }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const v = Math.max(0, Math.min(1, value))
  return (
    <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
      <svg width={size} height={size} style={{ transform: 'rotate(-90deg)' }}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(148,163,255,.15)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - v)} style={{ transition: 'stroke-dashoffset .8s cubic-bezier(.2,.8,.2,1)' }} />
      </svg>
      <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', fontWeight: 800, fontSize: size * 0.24 }}>
        {children ?? label ?? `${Math.round(v * 100)}%`}
      </div>
    </div>
  )
}

export function Bar({ value, max = 1, color = '#8b5cf6' }) {
  return <div className="bar"><div style={{ width: `${Math.min(100, (value / (max || 1)) * 100)}%`, background: color }} /></div>
}

export function Empty({ emoji = '🌌', title, children }) {
  return (
    <div className="empty">
      <div className="big-emoji">{emoji}</div>
      <h3 style={{ color: 'var(--text)', marginBottom: 6 }}>{title}</h3>
      <div>{children}</div>
    </div>
  )
}

export function Loading() {
  return (
    <div className="stack">
      <div className="skeleton" style={{ height: 40, width: '40%' }} />
      <div className="grid g3">{[0, 1, 2].map((i) => <div key={i} className="skeleton" style={{ height: 160 }} />)}</div>
      <div className="skeleton" style={{ height: 260 }} />
    </div>
  )
}

export const fadeUp = { initial: { opacity: 0, y: 14 }, animate: { opacity: 1, y: 0 } }

/** true en pantallas de móvil (se actualiza al girar el teléfono) */
export function useIsMobile(bp = 860) {
  const [m, setM] = useState(() => typeof window !== 'undefined' && window.innerWidth <= bp)
  useEffect(() => {
    const on = () => setM(window.innerWidth <= bp)
    window.addEventListener('resize', on)
    return () => window.removeEventListener('resize', on)
  }, [bp])
  return m
}
