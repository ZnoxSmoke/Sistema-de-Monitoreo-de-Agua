import { Link, Navigate, NavLink, Route, Routes } from 'react-router'

import Dashboard from './pages/Dashboard.jsx'
import Setup from './pages/Setup.jsx'

export default function App() {
  return (
    <>
      <header className="app-header">
        <Link to="/" className="brand">
          <span className="brand-mark" aria-hidden="true">
            ◉
          </span>
          Nivel del agua
        </Link>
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
