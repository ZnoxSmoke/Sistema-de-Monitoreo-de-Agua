// Validación del formulario de setup (la API valida lo mismo con Pydantic).

// Límites del perfil `real` (tinaco). Se usan mientras llega `GET /api/limits` o si falla;
// la API siempre valida con el perfil activo (`real` o `banco`, recipientes de 0.5–6 L).
export const REAL_LIMITS = { profile: 'real', capacity_min_l: 450, capacity_max_l: 2500 }
export const VOLUME_WARNING_RATIO = 0.1

const formatLimit = (value) => value.toLocaleString('es-MX')

/** Texto del rango de capacidad, p. ej. "Entre 450 y 2,500 L". */
export const capacityRangeText = (limits = REAL_LIMITS) =>
  `Entre ${formatLimit(limits.capacity_min_l)} y ${formatLimit(limits.capacity_max_l)} L`

export const RAW_RETENTION_OPTIONS = [
  { value: 3, label: '3 días' },
  { value: 5, label: '5 días' },
  { value: 7, label: '1 semana' },
]

export const HISTORY_RETENTION_OPTIONS = [
  { value: 1, label: '1 semana' },
  { value: 2, label: '2 semanas' },
  { value: 3, label: '3 semanas' },
  { value: 4, label: '4 semanas' },
]

const toNumber = (value) => (value === '' || value === null ? NaN : Number(value))

/** Devuelve un objeto `{ campo: mensaje }`; vacío si todo es válido. */
export function validateConfig(values, limits = REAL_LIMITS) {
  const errors = {}
  const capacity = toNumber(values.capacity_l)
  const diameter = toNumber(values.diameter_m)
  const height = toNumber(values.height_m)
  const rawDays = Number(values.raw_retention_days)
  const historyWeeks = Number(values.history_retention_weeks)

  if (!Number.isFinite(capacity)) {
    errors.capacity_l = 'Ingresa la capacidad en litros'
  } else if (capacity < limits.capacity_min_l || capacity > limits.capacity_max_l) {
    errors.capacity_l = `La capacidad debe estar entre ${formatLimit(limits.capacity_min_l)} y ${formatLimit(limits.capacity_max_l)} L`
  }
  if (!Number.isFinite(diameter) || diameter <= 0) {
    errors.diameter_m = 'El diámetro debe ser mayor que 0'
  }
  if (!Number.isFinite(height) || height <= 0) {
    errors.height_m = 'La altura debe ser mayor que 0'
  }
  if (!RAW_RETENTION_OPTIONS.some((o) => o.value === rawDays)) {
    errors.raw_retention_days = 'Elige una opción válida'
  }
  if (!HISTORY_RETENTION_OPTIONS.some((o) => o.value === historyWeeks)) {
    errors.history_retention_weeks = 'Elige una opción válida'
  } else if (historyWeeks * 7 <= rawDays) {
    errors.history_retention_weeks =
      'Los históricos deben conservarse más tiempo que los datos crudos'
  }
  return errors
}

/** Volumen geométrico del cilindro (solo para advertir sobre la capacidad declarada). */
export function cylinderVolumeL(diameterM, heightM) {
  const radius = diameterM / 2
  return Math.PI * radius ** 2 * heightM * 1000
}

/** Advertencia (no bloqueante) si el volumen calculado difiere > 10 % de la capacidad. */
export function volumeWarning(values) {
  const capacity = toNumber(values.capacity_l)
  const diameter = toNumber(values.diameter_m)
  const height = toNumber(values.height_m)
  if (![capacity, diameter, height].every((v) => Number.isFinite(v) && v > 0)) return null
  const volume = cylinderVolumeL(diameter, height)
  if (Math.abs(volume - capacity) / capacity <= VOLUME_WARNING_RATIO) return null
  return `Con ese diámetro y altura el volumen sería de ${Math.round(volume)} L, más de un 10 % distinto de la capacidad declarada.`
}

/** Convierte los valores del formulario al payload de `PUT /api/config`. */
export function toConfigPayload(values) {
  return {
    capacity_l: Number(values.capacity_l),
    diameter_m: Number(values.diameter_m),
    height_m: Number(values.height_m),
    raw_retention_days: Number(values.raw_retention_days),
    history_retention_weeks: Number(values.history_retention_weeks),
  }
}
