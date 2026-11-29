# Contrato de la API

Base: `http://<host>:8000`. JSON en UTF-8. Fechas en **ISO 8601 UTC**.
Documentación interactiva generada por FastAPI: `/docs` (Swagger) y `/redoc`.

## Clientes

| Cliente | Header | Efecto |
|---|---|---|
| ESP32 / simulador | *(ninguno especial)* | `GET /api/config` y `POST /api/readings` actualizan `last_seen`. |
| Frontend | `X-Client: web` | No actualiza `last_seen`. |

El simulador y el ESP32 usan **exactamente** las mismas peticiones. Lo único que cambia entre uno y otro es la URL base.

---

## `GET /api/config` (ESP32 y frontend)

`200`, JSON plano:

```json
{
  "capacity_l": 1000.0,
  "diameter_m": 1.1,
  "height_m": 1.05,
  "raw_retention_days": 3,
  "history_retention_weeks": 2,
  "version": 4,
  "updated_at": "2026-01-10T12:00:00Z"
}
```

- `404 {"detail": "Configuración no definida"}` si aún no se hizo el setup.
- El ESP32 compara `version` con la que tiene guardada. Si cambió, recalcula con las nuevas medidas.

## `PUT /api/config` (frontend)

Cuerpo:

```json
{
  "capacity_l": 1000,
  "diameter_m": 1.1,
  "height_m": 1.05,
  "raw_retention_days": 3,
  "history_retention_weeks": 2
}
```

| Campo | Regla |
|---|---|
| `capacity_l` | Rango del perfil activo: **450 ≤ x ≤ 2500** (`real`, por defecto) o **0.5 ≤ x ≤ 6** (`banco`, recipientes de prueba). Fuera de rango → `422` "La capacidad debe estar entre X y Y L". |
| `diameter_m`, `height_m` | > 0 |
| `raw_retention_days` | 3, 5 o 7 |
| `history_retention_weeks` | 1, 2, 3 o 4, y `semanas · 7 > raw_retention_days` |

`200`: lo mismo que `GET` más `computed_volume_l` y `warning`. `warning` es un texto si `π·(d/2)²·h·1000` difiere más de un 10 % de `capacity_l`, o `null` si no. La advertencia no bloquea el guardado. `422` si algún campo no es válido.

## `POST /api/readings` (ESP32)

Solo se envía cuando el cambio supera el **umbral de envío** del dispositivo: `max(min(0.1 L, 0.1 % capacidad), área_m² · 2 mm)` (AGENTS.md, sección 4.2; Ø 1.1 m → 1.9 L; recipiente de 6 L Ø 0.2 m → 0.063 L). El firmware envía `liters` con hasta 3 decimales. La API no depende del umbral: acepta cualquier lectura válida. Payload mínimo:

```json
{"liters": 512.37}
```

Con hora confiable (NTP):

```json
{"liters": 512, "timestamp": "2026-01-10T11:59:00Z"}
```

`201`, JSON plano:

```json
{"id": 123, "liters": 512.37}
```

| Caso | Comportamiento |
|---|---|
| Sin `timestamp` | Se usa la hora del servidor (UTC). |
| `timestamp` sin zona horaria | Se interpreta como UTC. |
| `timestamp` > 60 s en el futuro | Se usa la hora del servidor. |
| `liters` entero o decimal | Aceptado. |
| `liters` < 0, cadena, booleano, `null` o ausente | `422`. |
| `liters` > capacidad | Se guarda acotado a la capacidad. |
| Campos desconocidos | Se ignoran. |
| Duplicado (mismo `timestamp` y `liters`) | `201` con el `id` existente, sin insertar de nuevo. |
| Lectura tardía | Se guarda y se ordena por su `timestamp`. |
| Sin configuración | Se guarda sin acotar. |

## `GET /api/readings/latest` (frontend)

`200`:

```json
{"id": 123, "liters": 725.0, "created_at": "2026-01-10T11:58:00Z", "capacity_l": 1000.0, "percentage": 72.5}
```

`404` si no hay lecturas. `percentage` es `null` si no hay configuración.

## `GET /api/readings?from=&to=` (frontend)

- `from` y `to` son opcionales, en ISO 8601. Por defecto, `to` = ahora y `from` = `to − 24 h`.
- Devuelve una lista `[{id, liters, created_at}]` ordenada por tiempo. Incluye primero la última lectura anterior a `from`, que es el valor vigente al inicio del rango.
- `422` si `from >= to`.

## `GET /api/stats` (frontend)

Estadísticas **ponderadas por tiempo** de los litros restantes en el periodo vigente:

```json
{
  "period_start": "2026-01-10T00:00:00Z",
  "period_end": "2026-01-10T12:00:00Z",
  "scheduled_end": "2026-01-13T00:00:00Z",
  "avg": 745.2, "std_dev": 12.4, "max": 760.0, "min": 725.0,
  "samples": 3
}
```

- Si no hay datos, `avg`, `std_dev`, `max` y `min` son `null` y `samples` es `0`.
- `404` si no hay configuración.
- Cada lectura se considera vigente hasta la siguiente. El promedio es `Σ litrosᵢ·duraciónᵢ / Σ duraciónᵢ`, y la desviación estándar es la poblacional, con la misma ponderación.

## `GET /api/history` (frontend)

Lista de periodos archivados (una barra del histograma cada uno), en orden cronológico:

```json
[{"period_start": "2026-01-07T00:00:00Z", "period_end": "2026-01-10T00:00:00Z",
  "avg": 702.3, "std_dev": 55.8, "max": 880.0, "min": 610.0, "samples": 140}]
```

## `GET /api/limits` (frontend)

Rango de capacidad que acepta esta instancia (lo usa el setup para validar en el cliente):

```json
{"profile": "real", "capacity_min_l": 450.0, "capacity_max_l": 2500.0}
```

Con `CAPACITY_PROFILE=banco` (instancia del banco de pruebas, base `agua_banco`): `{"profile": "banco", "capacity_min_l": 0.5, "capacity_max_l": 6.0}`. El dispositivo no usa este endpoint.

## `GET /api/status` (frontend)

```json
{"online": true, "last_seen": "2026-01-10T11:59:55Z"}
```

`online` es `true` si el dispositivo consultó la API en los últimos `DEVICE_OFFLINE_SECONDS` (30 s por defecto).
