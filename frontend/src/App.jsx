import { Link, Navigate, NavLink, Route, Routes } from 'react-router'

import { api } from './api/client.js'
import { usePolling } from './hooks/usePolling.js'
import Dashboard from './pages/Dashboard.jsx'
import Setup from './pages/Setup.jsx'

export default function App() {
  const limits = usePolling((signal) => api.getLimits({ signal }), 60_000)
  const bench = limits.data?.profile === 'banco'

  return (
    <>
      <header className="app-header">
        <Link to="/" className="brand">
          <span className="brand-mark" aria-hidden="true">
            ◉
          </span>
          Nivel del agua
        </Link>
        {bench && (
          <span className="badge bench" title="Instancia para recipientes pequeños (0.1–2 L)">
            <span className="badge-dot" aria-hidden="true" />
            <span className="badge-text">Banco de pruebas</span>
          </span>
        )}
        <nav className="nav" aria-label="Principal">
          <NavLink to="/" end>
            Panel
          </NavLink>
          <NavLink to="/setup">Configuración</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/setup" element={<Setup />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  )
}
