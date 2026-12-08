/** Avatar generado a partir de una semilla: cada agente tiene su cara única, sin imágenes externas. */
function hash(str) {
  let h = 2166136261
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) }
  return () => { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 10000) / 10000 }
}

const SKINS = ['#ffd7b5', '#f1c27d', '#e0ac69', '#c68642', '#8d5524', '#a5b4fc', '#99f6e4', '#fbcfe8']

export default function Avatar({ seed = 'x', color = '#8b5cf6', size = 44, maverick = false, ring = false, title }) {
  const r = hash(seed)
  const id = 'a' + Math.floor(r() * 1e8)
  const skin = SKINS[Math.floor(r() * SKINS.length)]
  const head = Math.floor(r() * 3)
  const eyes = Math.floor(r() * 4)
  const mouth = Math.floor(r() * 3)
  const extra = Math.floor(r() * 4)
  const hairHue = Math.floor(r() * 360)
  const hair = maverick ? `hsl(${hairHue} 85% 66%)` : `hsl(${hairHue} 35% 28%)`

  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={title} style={{ flexShrink: 0, display: 'block' }}>
      {title && <title>{title}</title>}
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={color} />
          <stop offset="1" stopColor={color} stopOpacity=".45" />
        </linearGradient>
      </defs>
      <circle cx="32" cy="32" r="32" fill={`url(#${id})`} />
      {ring && <circle cx="32" cy="32" r="30.5" fill="none" stroke="#fff" strokeOpacity=".7" strokeWidth="2" />}
      {/* cuello y hombros */}
      <path d="M14 64 Q16 48 32 47 Q48 48 50 64 Z" fill="#0f172a" opacity=".85" />
      <path d="M26 47 L32 53 L38 47" fill="none" stroke={color} strokeWidth="2" />
      {/* cabeza */}
      {head === 0 && <circle cx="32" cy="29" r="14" fill={skin} />}
      {head === 1 && <rect x="18" y="15" width="28" height="29" rx="10" fill={skin} />}
      {head === 2 && <ellipse cx="32" cy="29" rx="13" ry="15" fill={skin} />}
      {/* pelo / antena */}
      {maverick ? (
        <path d="M16 24 L19 9 L24 18 L28 5 L32 16 L37 4 L40 17 L46 8 L47 23 Q32 14 16 24 Z" fill={hair} />
      ) : extra === 0 ? (
        <path d="M18 25 Q18 12 32 12 Q46 12 46 25 Q40 17 32 18 Q24 17 18 25 Z" fill={hair} />
      ) : extra === 1 ? (
        <g><line x1="32" y1="14" x2="32" y2="6" stroke="#cbd5e1" strokeWidth="2" /><circle cx="32" cy="5" r="3" fill={color} /></g>
      ) : extra === 2 ? (
        <path d="M17 27 Q15 10 32 11 Q49 10 47 27 L44 20 Q32 24 20 20 Z" fill={hair} />
      ) : (
        <path d="M19 22 Q22 11 33 12 Q44 12 45 22 Q38 15 30 17 Q24 18 19 22 Z" fill={hair} />
      )}
      {/* ojos */}
      {eyes === 0 && <g fill="#0f172a"><circle cx="26.5" cy="29" r="2.2" /><circle cx="37.5" cy="29" r="2.2" /></g>}
      {eyes === 1 && <rect x="21" y="26" width="22" height="6" rx="3" fill="#0f172a" opacity=".85" />}
      {eyes === 1 && <rect x="23" y="27.5" width="7" height="2" rx="1" fill={color} />}
      {eyes === 2 && <g><circle cx="26.5" cy="29" r="3.4" fill="#fff" /><circle cx="37.5" cy="29" r="3.4" fill="#fff" /><circle cx="27.2" cy="29.5" r="1.7" fill="#0f172a" /><circle cx="38.2" cy="29.5" r="1.7" fill="#0f172a" /></g>}
      {eyes === 3 && <g fill="none" stroke="#0f172a" strokeWidth="2" strokeLinecap="round"><path d="M23.5 30 Q26.5 26.5 29.5 30" /><path d="M34.5 30 Q37.5 26.5 40.5 30" /></g>}
      {extra === 3 && !maverick && <g fill="none" stroke="#0f172a" strokeWidth="1.6"><circle cx="26.5" cy="29" r="4.5" /><circle cx="37.5" cy="29" r="4.5" /><line x1="31" y1="29" x2="33" y2="29" /></g>}
      {/* boca */}
      {mouth === 0 && <path d="M27 36 Q32 40 37 36" fill="none" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />}
      {mouth === 1 && <line x1="28" y1="37" x2="36" y2="37" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" />}
      {mouth === 2 && <ellipse cx="32" cy="37" rx="2.6" ry="2" fill="#0f172a" />}
      {maverick && (
        <g>
          <circle cx="51" cy="51" r="10" fill="#0f172a" />
          <path d="M52.5 43.5 L47 52 L51 52 L49.5 58.5 L55.5 49.5 L51.5 49.5 Z" fill="#fbbf24" />
        </g>
      )}
    </svg>
  )
}
