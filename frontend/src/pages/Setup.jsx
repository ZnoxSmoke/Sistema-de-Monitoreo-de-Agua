import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { ApiError, api } from '../api/client.js'
import Banner from '../components/Banner.jsx'
import StateMessage from '../components/StateMessage.jsx'
import {
  capacityRangeText,
  HISTORY_RETENTION_OPTIONS,
  RAW_RETENTION_OPTIONS,
  REAL_LIMITS,
  toConfigPayload,
  validateConfig,
  volumeWarning,
} from '../utils/validation.js'

const EMPTY_FORM = {
  capacity_l: '',
  diameter_m: '',
  height_m: '',
  raw_retention_days: '3',
  history_retention_weeks: '2',
}

const toForm = (config) => ({
  capacity_l: String(config.capacity_l),
  diameter_m: String(config.diameter_m),
  height_m: String(config.height_m),
  raw_retention_days: String(config.raw_retention_days),
  history_retention_weeks: String(config.history_retention_weeks),
})

/** Convierte los errores 422 de FastAPI en `{ campo: mensaje }`. */
function serverFieldErrors(error) {
  if (!(error instanceof ApiError) || !Array.isArray(error.detail)) return {}
  return Object.fromEntries(
    error.detail.map((d) => [d.loc?.at(-1) ?? 'form', d.msg?.replace(/^Value error, /, '')]),
  )
}

export default function Setup() {
  const [values, setValues] = useState(EMPTY_FORM)
  const [touched, setTouched] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [loadState, setLoadState] = useState({ loading: true, error: null })
  const [saving, setSaving] = useState(false)
  const [result, setResult] = useState(null)
  const [serverErrors, setServerErrors] = useState({})
  const [limits, setLimits] = useState(REAL_LIMITS)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    // Si /api/limits falla se usan los límites reales; la API valida de todos modos.
    const limitsRequest = api.getLimits({ signal }).catch(() => null)
    Promise.all([api.getConfig({ signal }), limitsRequest])
      .then(([config, activeLimits]) => {
        if (activeLimits) setLimits(activeLimits)
        if (config) setValues(toForm(config))
        setLoadState({ loading: false, error: null })
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setLoadState({ loading: false, error })
      })
    return () => controller.abort()
  }, [])

  const activeServerErrors = Object.fromEntries(
    Object.entries(serverErrors).filter(([, message]) => message),
  )
  const errors = { ...validateConfig(values, limits), ...activeServerErrors }
  const warning = volumeWarning(values)
  const showError = (field) => (submitted || touched[field]) && errors[field]

  const update = (field) => (event) => {
    setValues((prev) => ({ ...prev, [field]: event.target.value }))
    setServerErrors((prev) => ({ ...prev, [field]: undefined, form: undefined }))
    setResult(null)
  }
  const blur = (field) => () => setTouched((prev) => ({ ...prev, [field]: true }))

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitted(true)
    setResult(null)
    if (Object.keys(validateConfig(values, limits)).length > 0) return
    setSaving(true)
    try {
      const saved = await api.saveConfig(toConfigPayload(values))
      setValues(toForm(saved))
      setServerErrors({})
      setResult({ kind: 'success', saved })
    } catch (error) {
      setServerErrors(serverFieldErrors(error))
      setResult({ kind: 'error', message: error.message })
    } finally {
      setSaving(false)
    }
  }

  if (loadState.loading) {
    return (
      <section className="page">
        <StateMessage kind="loading" title="Cargando configuración…" />
      </section>
    )
  }

  const fieldProps = (field) => ({
    id: field,
    name: field,
    value: values[field],
    onChange: update(field),
    onBlur: blur(field),
    'aria-invalid': Boolean(showError(field)),
    'aria-describedby': showError(field) ? `${field}-error` : `${field}-hint`,
  })

  const fieldError = (field) =>
    showError(field) && (
      <span className="field-error" id={`${field}-error`}>
        {errors[field]}
      </span>
    )

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h1>Configuración del contenedor</h1>
          <p>El dispositivo aplica los cambios en su siguiente consulta (≈ 10 s).</p>
        </div>
        <Link className="button" to="/">
          Volver al panel
        </Link>
      </header>

      {limits.profile === 'banco' && (
        <Banner kind="warn">
          Banco de pruebas: esta instancia acepta recipientes de{' '}
          {limits.capacity_min_l.toLocaleString('es-MX')} a{' '}
          {limits.capacity_max_l.toLocaleString('es-MX')} L. No es la instalación real.
        </Banner>
      )}
      {loadState.error && (
        <Banner kind="error">
          No se pudo cargar la configuración actual: {loadState.error.message}.
        </Banner>
      )}
      {result?.kind === 'success' && (
        <Banner kind="success">
          Configuración guardada (versión {result.saved.version}).
          {result.saved.warning && <p>{result.saved.warning}</p>}
        </Banner>
      )}
      {result?.kind === 'error' && (
        <Banner kind="error">No se pudo guardar: {result.message}.</Banner>
      )}

      <form className="form" onSubmit={handleSubmit} noValidate>
        <fieldset className="fieldset">
          <legend>Contenedor (cilindro vertical)</legend>
          <div className="field">
            <label htmlFor="capacity_l">Capacidad (litros)</label>
            <input
              className="input"
              type="number"
              inputMode="decimal"
              min={limits.capacity_min_l}
              max={limits.capacity_max_l}
              step="any"
              {...fieldProps('capacity_l')}
            />
            <span className="field-hint" id="capacity_l-hint">
              {capacityRangeText(limits)}
            </span>
            {fieldError('capacity_l')}
          </div>
          <div className="field">
            <label htmlFor="diameter_m">Diámetro (metros)</label>
            <input
              className="input"
              type="number"
              inputMode="decimal"
              min="0"
              step="any"
              {...fieldProps('diameter_m')}
            />
            <span className="field-hint" id="diameter_m-hint">
              Diámetro interior
            </span>
            {fieldError('diameter_m')}
          </div>
          <div className="field">
            <label htmlFor="height_m">Altura (metros)</label>
            <input
              className="input"
              type="number"
              inputMode="decimal"
              min="0"
              step="any"
              {...fieldProps('height_m')}
            />
            <span className="field-hint" id="height_m-hint">
              Altura útil del agua
            </span>
            {fieldError('height_m')}
          </div>
        </fieldset>

        {warning && <Banner kind="warn">{warning} Puedes guardar de todos modos.</Banner>}

        <fieldset className="fieldset">
          <legend>Retención de datos</legend>
          <div className="field">
            <label htmlFor="raw_retention_days">Archivar datos crudos cada</label>
            <select className="select" {...fieldProps('raw_retention_days')}>
              {RAW_RETENTION_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
            <span className="field-hint" id="raw_retention_days-hint">
              Se guardan sus estadísticas en el histórico y se borran los crudos
            </span>
            {fieldError('raw_retention_days')}
          </div>
          <div className="field">
            <label htmlFor="history_retention_weeks">Conservar históricos durante</label>
            <select className="select" {...fieldProps('history_retention_weeks')}>
              {HISTORY_RETENTION_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
            <span className="field-hint" id="history_retention_weeks-hint">
              Después se eliminan los periodos más antiguos
            </span>
            {fieldError('history_retention_weeks')}
          </div>
        </fieldset>

        <div className="actions">
          <button type="submit" className="button primary" disabled={saving}>
            {saving ? 'Guardando…' : 'Guardar configuración'}
          </button>
        </div>
      </form>
    </section>
  )
}
