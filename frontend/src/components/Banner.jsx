const ICONS = { warn: '!', error: '×', success: '✓' }

/** Aviso destacado en la parte superior de una página. */
export default function Banner({ kind = 'warn', children }) {
  return (
    <div className={`banner ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span className="banner-icon" aria-hidden="true">
        {ICONS[kind]}
      </span>
      <div>{children}</div>
    </div>
  )
}
