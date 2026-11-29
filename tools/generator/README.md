# Generador de datos ficticios del ESP32

Módulo independiente para que los desarrolladores **generen datos de entrada como si vinieran del ESP32** y los vean en la aplicación web. No importa nada del backend, del frontend ni del simulador, y solo usa la biblioteca estándar de Python. Habla con la API usando el mismo contrato que el hardware (AGENTS.md, secciones 6 y 8): `GET /api/config` y `POST /api/readings` con `{"liters", "timestamp"?}`, y solo envía una lectura si el cambio supera el umbral de envío del firmware: `max(0.1 L, área_m² · mm)`, con 2 mm por defecto (AGENTS.md §4.2).

Diferencia con `tools/simulator/`: el simulador recorre **escenarios de prueba** (caída de la API, duplicados, límites…). El generador produce **datos realistas para visualizar**: días de historial y una fuente continua en vivo.

> Úsalo siempre contra una API conectada a **`agua_sim`**, nunca contra la base del hardware real (regla 0.3.4).

## Levantar una instancia de la app para datos ficticios

Corre en paralelo a la instancia normal (8000/5173), sin interferir:

```bash
# API en :8001 contra agua_sim, con la retención desactivada (no borra datos)
cd backend
DATABASE_URL="$(grep ^DATABASE_URL_SIM= .env | cut -d= -f2-)" RETENTION_INTERVAL_SECONDS=0 \
  .venv/bin/alembic upgrade head
DATABASE_URL="$(grep ^DATABASE_URL_SIM= .env | cut -d= -f2-)" RETENTION_INTERVAL_SECONDS=0 \
  CORS_ORIGINS=http://localhost:5174 .venv/bin/uvicorn app.main:app --port 8001

# Web en :5174 apuntando a esa API (--bypass-lock: Vite 8 bloquea un 2.º dev server)
cd frontend
VITE_API_PROXY_TARGET=http://localhost:8001 npx vite --port 5174 --strictPort --bypass-lock
```

Si `agua_sim` aún no tiene configuración, haz el setup en `http://localhost:5174/setup`.

## Uso

```bash
cd tools/generator
# Historial: 12 días hasta ahora (idempotente con la misma --seed y el mismo rango)
python esp32_generator.py --api http://localhost:8001 historial --days 12
# Historial que termina en un momento y nivel concretos
python esp32_generator.py historial --days 7 --until 2026-11-28T06:00:00Z --end-liters 300
# En vivo: ciclo de 10 s, continúa desde el último nivel registrado (Ctrl+C para detener)
python esp32_generator.py --api http://localhost:8001 vivo
```

| Opción | Modo | Descripción |
|---|---|---|
| `--api` | ambos | URL base (por defecto `$GENERATOR_API_URL` o `http://localhost:8001`). |
| `--seed` | ambos | Semilla (por defecto 2026). |
| `--threshold-mm` | ambos | Umbral de envío en mm de agua (2, igual que el firmware). |
| `--days` | historial | Días hacia atrás (12). |
| `--until` | historial | Fin del historial en ISO 8601 (por defecto, ahora; no puede ser futuro). |
| `--start-percent` | historial | Nivel inicial en % (85). |
| `--end-liters`, `--steer-hours` | historial | Nivel final y horas para llegar a él (2). La bomba se pausa durante el ajuste. |
| `--speed` | vivo | Aceleración del reloj del modelo (1). |
| `--start-liters` | vivo | Nivel inicial (por defecto, el último registrado). |

## Modelo de datos ficticio

- **Consumo doméstico** con una probabilidad distinta por hora local: picos de 6 a 9 h, de 12 a 15 h y de 19 a 22 h, casi nada de madrugada y un 20 % más los fines de semana. Cada uso dura de segundos a 20 min, a 0.04–0.20 L/s.
- **Bomba:** rellena a 0.35 L/s cuando el nivel baja del 30 % y se detiene al llegar al 95 %. Además, a las 3 h bombea si el nivel está por debajo del 70 %.
- **Medición:** nivel más un ruido de ±0.04 L (menor que el umbral), acotado entre 0 y la capacidad.
- **Historial:** envía `timestamp`, como un ESP32 con NTP que sube lecturas guardadas. **Vivo:** no envía `timestamp` (se usa la hora del servidor) y consulta la config en cada ciclo, así que el dispositivo aparece "conectado".

> El histograma solo muestra barras cuando el job de retención archiva periodos cerrados, y ese job **borra los datos crudos** que archiva. Para conservar todo, la instancia de arriba corre con `RETENTION_INTERVAL_SECONDS=0`. Para archivar a mano: `DATABASE_URL=<agua_sim> python -m app.services.retention` desde `backend/`.
