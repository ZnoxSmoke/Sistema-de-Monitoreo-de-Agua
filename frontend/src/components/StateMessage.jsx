/** Mensaje para los estados de carga, error y sin datos. */
export default function StateMessage({ kind = 'empty', title, children }) {
  const role = kind === 'error' ? 'alert' : 'status'
  return (
    <div className={`state ${kind}`} role={role} aria-busy={kind === 'loading' || undefined}>
      {kind === 'loading' && <span className="spinner" aria-hidden="true" />}
      <span className="state-title">{title}</span>
      {children && <div>{children}</div>}
    </div>
  )
}
