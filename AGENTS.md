# AGENTS.md — Sistema de detección del Nivel del Agua

Guía para agentes de código (y personas) que trabajen en este repositorio. Léela completa antes de modificar código. **La sección 0 es obligatoria y tiene prioridad sobre el resto.**

## 0. Alcance y reglas críticas (LEER PRIMERO)

### 0.1 Alcance de este documento

**Dentro del alcance:**

- Backend: FastAPI + SQLAlchemy + PostgreSQL.
- Frontend: React + react-chartjs-2.
- Herramientas de prueba con **datos ficticios** (simulador del ESP32, seeds, fixtures).

**Fuera del alcance (no tocar):**

- La programación del ESP32 (MicroPython), el cableado, el sensor HC-SR04 y cualquier componente físico. Eso lo desarrolla el equipo por separado.
- Este documento solo describe el **contrato** que el backend debe cumplir (sección 8) para que el hardware real se integre sin sorpresas.

### 0.2 DEBES

1. Implementar la API y el frontend conforme a los requisitos (sección 4) y al contrato (sección 6).
2. Tratar al backend como si recibiera datos de un **ESP32 real**: el simulador y el hardware deben ser indistinguibles para la API (sección 0.4).
3. Hacer todas las pruebas **únicamente con datos ficticios** (sección 11).
4. Recibir los **litros ya calculados** por el ESP32; la API nunca calcula litros a partir de distancias.
5. Validar las entradas en cliente y en servidor (rango de capacidad 450–2500 L, diámetro y altura > 0).
6. Actualizar este archivo, el cliente del frontend y el simulador en el mismo cambio cuando se modifique un endpoint o un payload.

### 0.3 NO DEBES

1. **No escribir, modificar ni generar** código de firmware (MicroPython), esquemas de cableado ni lógica del HC-SR04, ni siquiera "de ejemplo". La carpeta `firmware/` no se crea ni se edita.
2. **No recalcular litros** desde la distancia en el backend ni en el frontend.
3. **No incluir lógica de simulación en código de producción:** nada de banderas tipo `if SIMULATION`, endpoints de depuración que inyecten datos, ni datos falsos escritos a mano en componentes React.
4. **No mezclar datos ficticios con una base de datos real:** las pruebas y el simulador usan su propia base de datos (`DATABASE_URL_TEST` o equivalente).
5. **No crear pruebas ni mocks de componentes físicos** (sensor, WiFi del ESP32, etc.). Lo único que se simula es lo que el ESP32 le envía y le pide a la API.
6. No cambiar el **intervalo de 10 s**, el **umbral de 0.1 L**, el **rango de 450–2500 L** ni las opciones de retención sin confirmarlo.
7. Ver además la sección 12.

### 0.4 Principio de intercambiabilidad: simulador → hardware real

Al conectar el ESP32 real **no debe hacer falta ajustar la lógica** del backend ni del frontend. Para lograrlo:

- El simulador usa **los mismos endpoints, método, headers y forma de payload** que usará el ESP32 (sección 6). Si el simulador necesita algo que el hardware no podrá hacer, el diseño está mal.
- La única diferencia aceptable al pasar de simulador a hardware es la **URL base de la API** (y la red). Si hace falta tocar algo más, se considera un **defecto del backend o del contrato**.
- La API debe ser **tolerante** con un cliente de recursos limitados:
  - El `timestamp` es **opcional**: si no llega, se usa la hora del servidor en UTC.
  - `liters` puede llegar como entero o decimal.
  - Los campos desconocidos se ignoran.
  - No se asume que lleguen lecturas puntuales cada 10 s (solo llegan cuando hay cambio, ver 4.2).
  - Las lecturas duplicadas o con retraso no deben romper nada.
- Las respuestas deben ser **pequeñas y planas** (JSON sin anidar en `GET /api/config` y `POST /api/readings`) para que se puedan procesar fácilmente en un microcontrolador.
- La API debe aceptar **HTTP en red local** durante el desarrollo, y debe poder desplegarse con HTTPS sin cambiar el contrato.

## 1. Resumen del proyecto

Sistema de bajo costo que **mide, monitorea y muestra** el nivel de agua de un contenedor (tinaco/cisterna cilíndrica).

- **Hardware (referencia, fuera de alcance):** ESP32 + sensor ultrasónico HC-SR04, programado en **MicroPython**.
- **Backend:** API en **FastAPI** con **SQLAlchemy** sobre **PostgreSQL**.
- **Frontend:** **React** con **react-chartjs-2** (Chart.js) para las gráficas.
- **Comunicación:** el ESP32 envía los datos a la API por **HTTP/HTTPS** usando su WiFi.
- **Objetivo de UX:** mostrar en tiempo real el nivel (porcentaje + ilustración del contenedor), estadísticas del periodo e histograma de consumo.

## 2. Estructura del repositorio (convención)

> Si la estructura real difiere, actualiza esta sección en el mismo commit que la cambie.

```
/
├── AGENTS.md
├── README.md
├── docker-compose.yml        # PostgreSQL 18 (puerto 5433 del host)
├── .env.example              # plantilla de variables (copiar a .env y backend/.env)
├── docker/postgres/          # script que crea las bases agua_test y agua_sim
├── backend/                  # FastAPI + SQLAlchemy (entorno virtual propio en backend/.venv)
│   ├── requirements.txt      # dependencias de producción
│   ├── requirements-dev.txt  # + pruebas y lint (incluye requirements.txt)
│   ├── pyproject.toml        # configuración de ruff y pytest
│   ├── alembic.ini
│   ├── app/
│   │   ├── main.py           # app, CORS y tarea periódica de retención (lifespan)
│   │   ├── api/              # routers (config, readings, stats, history, status) y deps
│   │   ├── models/           # modelos SQLAlchemy
│   │   ├── schemas/          # esquemas Pydantic
│   │   ├── services/         # lógica de negocio (estadísticas, retención, dispositivo)
│   │   └── core/             # settings, sesión de BD, utilidades de tiempo
│   ├── alembic/              # migraciones
│   └── tests/                # pruebas con datos ficticios (base agua_test)
├── frontend/                 # React + Vite
│   └── src/
│       ├── pages/            # Dashboard, Setup
│       ├── components/       # TankIllustration, StatsTable, HistogramChart, LevelChart, …
│       ├── api/              # cliente HTTP
│       ├── hooks/            # usePolling
│       ├── charts/           # registro de Chart.js y colores desde los tokens
│       ├── utils/            # validación, formato, nivel
│       ├── styles/           # tokens.css (tema Ayu) y app.css
│       └── test/             # setup de Vitest, servidor msw y fixtures ficticios
├── tools/
│   ├── simulator/            # simulador del ESP32: escenarios de prueba (solo datos ficticios)
│   └── generator/            # generador de datos ficticios para visualizar (historial y en vivo)
├── firmware/                 # FUERA DE ALCANCE: no crear ni modificar (no existe)
└── docs/                     # contrato de API y decisiones
```

## 3. Comandos

> Herramientas: pip + venv (backend), npm (frontend), Docker Compose (PostgreSQL).

**Base de datos (PostgreSQL en Docker)**
```bash
cp .env.example .env && cp .env.example backend/.env   # ajustar credenciales si hace falta
docker compose up -d                      # crea agua_dev, agua_test y agua_sim (puerto 5433)
```

| Base | Uso |
|---|---|
| `agua_dev` (`DATABASE_URL`) | Desarrollo y ESP32 real. **Nunca** se le apunta el simulador. |
| `agua_test` (`DATABASE_URL_TEST`) | Pruebas automáticas (`pytest` la recrea con las migraciones). |
| `agua_sim` (`DATABASE_URL_SIM`) | API levantada para el simulador del ESP32. |

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt       # en producción: requirements.txt
alembic upgrade head                      # aplicar migraciones (agua_dev)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pytest                                    # pruebas (usa DATABASE_URL_TEST)
ruff check . && ruff format --check .     # lint y formato
python -m app.services.retention --now 2026-01-10T00:00:00Z   # job de retención manual
```

**Frontend**
```bash
cd frontend
npm install
npm run dev                               # desarrollo (proxy /api -> localhost:8000)
npm run build                             # producción
npm run lint                              # oxlint
npm test                                  # Vitest + msw (fixtures ficticios)
```

**Simulador del ESP32 (solo datos ficticios, contra agua_sim)**
```bash
# 1) API apuntando a la base del simulador (en otra terminal, desde backend/ con el venv activo)
export DATABASE_URL=$(grep ^DATABASE_URL_SIM= .env | cut -d= -f2-)
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
# 2) Simulador
cd tools/simulator
python esp32_simulator.py --api http://localhost:8000 --scenario consumo_normal --speed 1
python esp32_simulator.py --help          # lista de escenarios
```

**Generador de datos ficticios para visualizar (contra agua_sim)**: instancia paralela de la app en `:8001` (API, sin retención) y `:5174` (web). Ver `tools/generator/README.md`.
```bash
cd tools/generator
python esp32_generator.py --api http://localhost:8001 historial --days 12   # días pasados
python esp32_generator.py --api http://localhost:8001 vivo                  # tiempo real
```

## 4. Requisitos funcionales

### 4.1 Interfaz

1. **Pantalla de setup (ruta separada, p. ej. `/setup`)** con:
   1. Capacidad del contenedor: **450 a 2,500 litros**.
   2. Diámetro del contenedor, en **metros**.
   3. Altura del contenedor, en **metros**.
   4. Cada cuántos días se **limpian los datos crudos** y se guardan las estadísticas como históricos: **3 días, 5 días o una semana**.
   5. Cada cuántos días/semanas se **limpian los datos históricos** (una semana, dos semanas, …).
2. **Dashboard:** porcentaje restante/disponible con **ilustración del contenedor**.
3. **Tabla de estadísticas** del periodo definido: **promedio, desviación estándar, máximo y mínimo**.
4. **Histograma:** cada barra es el **promedio de un periodo** configurado por el usuario (3 días, 5 días o una semana).
5. Gráfica en tiempo real de **capacidad vs. tiempo de consumo**.

### 4.2 Hardware (ESP32) — referencia, fuera del alcance del agente

1. Recibe las características del contenedor cuando el usuario las cambia y **realiza los cálculos internamente**.
2. Lee la variación del agua **cada 10 segundos**. Si hay una diferencia **mayor a 0.1 litros (±)** respecto al último valor registrado, registra el cambio y **lo manda al backend**. Si no hay diferencia, no envía lectura.

### 4.3 Aplicación (API)

1. La API **recibe los litros restantes ya calculados** por el ESP32 (no recalcula desde la distancia cruda).

## 5. Reglas de dominio y cálculos

> **Referencia:** esto es lo que se espera que haga el ESP32 internamente en MicroPython. El backend y el frontend **no lo implementan**. Solo se usa aquí para entender los datos y para generar escenarios coherentes en el simulador.

El contenedor se modela como **cilindro vertical**.

```
radio_m          = diametro_m / 2
volumen_total_L  = π · radio_m² · altura_m · 1000
altura_agua_m    = altura_m − (distancia_sensor_agua_m − offset_sensor_m)
litros_restantes = π · radio_m² · altura_agua_m · 1000
porcentaje       = litros_restantes / capacidad_L · 100
```

- `distancia_sensor_agua_m` = distancia medida por el HC-SR04 (el sensor va montado arriba, mirando hacia el agua).
- `offset_sensor_m` = distancia entre el sensor y el borde superior del nivel máximo.
- El resultado se acota: `0 ≤ litros ≤ capacidad` y `0 ≤ porcentaje ≤ 100`.

**Reglas que sí aplican al backend y al frontend:**

- **Validación en setup:** capacidad entre **450 y 2500 L**; diámetro y altura > 0. Si `volumen_total_L` calculado difiere notablemente de la capacidad declarada (p. ej. > 10 %), **advertir** al usuario sin bloquear el guardado.
- **Estadísticas:** promedio, desviación estándar, máximo y mínimo sobre los **litros restantes** (una sola convención en toda la app).
- **Ponderación por tiempo:** como el ESP32 solo registra cambios, cada lectura se considera vigente hasta la siguiente. El promedio y la desviación estándar (y el promedio de cada barra del histograma) se calculan **ponderados por tiempo**, no como promedio simple de filas.
- **Retención de datos:**
  - Cada *N* días (3, 5 o 7) los datos crudos se **agregan en estadísticas históricas** (promedio, desv. estándar, máx., mín., rango del periodo) y luego se **eliminan los crudos**.
  - Cada *M* semanas/días configurados se **eliminan los históricos antiguos**.
  - La agregación debe ejecutarse **antes** de borrar los crudos y ser **idempotente** (si falla a la mitad, no se pierden ni duplican datos). Hazla en una transacción.
  - El job de retención recibe la **fecha actual como parámetro inyectable** para poder probarlo sin esperar días reales.

## 6. Contrato de API

> Implementado en `backend/app/api/`. Detalle completo con ejemplos en `docs/api.md`. Si cambias un endpoint o payload, actualiza esta sección, `docs/api.md`, el cliente del frontend y el simulador en el mismo cambio.

| Método | Ruta | Quién lo usa | Descripción |
|---|---|---|---|
| `GET` | `/api/config` | ESP32 y frontend | Configuración actual (capacidad, diámetro, altura, retención) con `version`/`updated_at`. JSON **plano**. Cada consulta del ESP32 actualiza su `last_seen`. |
| `PUT` | `/api/config` | Frontend | Guarda la configuración desde la pantalla de setup. |
| `POST` | `/api/readings` | ESP32 | Envía `{ "liters": number, "timestamp"?: ISO 8601 UTC }` **solo cuando hay cambio > 0.1 L**. Responde `201` con cuerpo mínimo. |
| `GET` | `/api/readings/latest` | Frontend | Última lectura registrada (porcentaje e ilustración). |
| `GET` | `/api/readings?from=&to=` | Frontend | Lecturas crudas para la gráfica en tiempo real. |
| `GET` | `/api/stats` | Frontend | Promedio, desv. estándar, máx. y mín. del periodo vigente. |
| `GET` | `/api/history` | Frontend | Promedios por periodo para el histograma. |
| `GET` | `/api/status` | Frontend | `{ online, last_seen }`: si el dispositivo está consultando la API. |

Reglas del contrato:

- **Validación de `POST /api/readings`:** `liters` debe ser numérico y ≥ 0 (si no, `422`). Un valor por encima de la capacidad se guarda **acotado** a la capacidad.
- **Cómo recibe el ESP32 la configuración:** el ESP32 normalmente no es accesible desde fuera de la red, así que la vía por defecto es **sondeo (polling)**: consulta `GET /api/config` en cada ciclo y, si cambió la `version`, actualiza su configuración local y recalcula. No cambies a otro mecanismo (WebSocket, MQTT) sin acordarlo.
- **Estado del dispositivo:** como las lecturas solo llegan cuando hay cambio, que no lleguen lecturas **no significa** que el sensor esté desconectado. La conexión se determina con `last_seen` (consultas de config); se considera desconectado si pasan más de ~30 s sin consultas.
- **Tiempo real en el frontend:** polling a `/api/readings/latest` y `/api/status` cada ~10 s. Server-Sent Events o WebSocket son opcionales y requieren acuerdo previo.

Decisiones de implementación (acordadas):

- **Header `X-Client: web`:** el frontend lo envía en **todas** sus peticiones. Las peticiones **sin** ese header se consideran del dispositivo (ESP32 o simulador) y actualizan `last_seen`. El ESP32 no necesita enviar ningún header especial. Sin esto, el propio dashboard marcaría al dispositivo como "en línea" al consultar `GET /api/config`.
- **`last_seen`** se actualiza con `GET /api/config` y también con `POST /api/readings` del dispositivo.
- **`GET /api/config` sin configuración:** responde `404` (y aun así cuenta como consulta del dispositivo). El ESP32 debe seguir sondeando hasta que se haga el setup.
- **Respuesta de `GET /api/config`:** `{capacity_l, diameter_m, height_m, raw_retention_days, history_retention_weeks, version, updated_at}`. `version` es un entero que se incrementa en cada `PUT`.
- **`PUT /api/config`** devuelve lo mismo más `computed_volume_l` y `warning` (texto o `null`) si el volumen del cilindro difiere > 10 % de la capacidad. La advertencia no bloquea el guardado.
- **Retención permitida:** `raw_retention_days` ∈ {3, 5, 7}; `history_retention_weeks` ∈ {1, 2, 3, 4} y siempre `history_retention_weeks · 7 > raw_retention_days`.
- **`POST /api/readings`:** `liters` estricto (número entero o decimal, no cadenas ni booleanos). Responde `201 {"id", "liters"}`. Un duplicado exacto (mismo `timestamp` y `liters`) no se inserta otra vez y devuelve el `id` existente. Un `timestamp` adelantado más de 60 s respecto al servidor se reemplaza por la hora del servidor. Las lecturas que llegan tarde se ordenan por su `timestamp`.
- **`GET /api/readings?from=&to=`:** por defecto, últimas 24 h. Incluye como primer elemento la última lectura anterior a `from` (el valor vigente al inicio del rango) para dibujar la línea escalonada.
- **`GET /api/stats`:** periodo vigente = desde el fin del último periodo archivado (o medianoche UTC del día de la primera lectura) hasta ahora. Devuelve `period_start`, `period_end`, `scheduled_end`, `avg`, `std_dev`, `max`, `min` (nulos si no hay datos) y `samples`. `404` si no hay configuración.

## 7. Base de datos (PostgreSQL + SQLAlchemy)

Tablas (migración inicial `backend/alembic/versions/0001_esquema_inicial.py`):

- `container_config` — capacity_l, diameter_m, height_m, raw_retention_days (3/5/7), history_retention_weeks (1–4), version, updated_at. Una sola fila (`id = 1`, con restricción CHECK).
- `readings` — id, liters, created_at (índice por `created_at`). Datos crudos (solo cambios).
- `history_periods` — id, period_start (**único**, hace idempotente la agregación), period_end, avg, std_dev, max, min, samples. Datos históricos para el histograma.
- `device_status` — una sola fila (`id = 1`) con `last_seen_at`.

Job de retención (`backend/app/services/retention.py`): se ejecuta dentro de la API cada `RETENTION_INTERVAL_SECONDS` (por defecto 1 h; `0` lo desactiva) y también a mano con `python -m app.services.retention [--now ISO]`. Los periodos de N días se encadenan desde el fin del último periodo archivado. Cada periodo se agrega y se borran sus crudos **en una sola transacción** (upsert por `period_start`). Se conserva siempre la última lectura del periodo cerrado, porque es el valor vigente al empezar el siguiente. Si no hubo lecturas pero sí un valor vigente, el periodo se archiva con ese valor (`samples = 0`). Las lecturas que llegan tarde a un periodo ya archivado no lo modifican.

Reglas:

- Todos los cambios de esquema pasan por **migraciones Alembic**; no edites tablas a mano ni uses `create_all()` en producción.
- Guarda las fechas en **UTC** y conviértelas a zona horaria local solo en la interfaz.
- Configura la conexión por variable de entorno (`DATABASE_URL`); nunca la escribas en el código.

## 8. Contrato con el firmware (solo referencia, NO implementar)

Esta sección existe para que el backend esté listo cuando se conecte el hardware real. El agente **no escribe ni modifica** código de firmware.

**Lo que hará el ESP32:**

1. Cada 10 s mide, calcula los litros internamente y compara con el último valor registrado.
2. Si la diferencia es mayor a 0.1 L, hace `POST /api/readings` con `{ "liters": ... }` (con `timestamp` solo si dispone de hora confiable).
3. En cada ciclo consulta `GET /api/config`; si cambia `version`, recalcula con las nuevas características.
4. Si falla la red, reintenta con espera acotada y no detiene su ciclo de medición.

**Lo que el backend garantiza:**

- Los endpoints y el formato descritos en la sección 6, sin cambios entre simulador y hardware.
- Respuestas pequeñas, planas y rápidas.
- Tolerancia a ausencia de `timestamp`, a duplicados y a retrasos.

**Notas informativas para el equipo de hardware** (no son tareas del agente): el pin ECHO del HC-SR04 entrega 5 V y el ESP32 tolera 3.3 V, por lo que se requiere divisor de voltaje o level shifter; las credenciales WiFi y la URL de la API no deben subirse al repositorio.

## 9. Frontend (React + react-chartjs-2)

- Dos pantallas: **Dashboard** y **Setup** (rutas separadas, p. ej. con `react-router`).
- Componentes clave: `TankIllustration` (ilustración del contenedor con relleno proporcional al porcentaje), `LevelChart` (capacidad vs. tiempo), `StatsTable`, `HistogramChart` (barras = promedio por periodo).
- `LevelChart` debe dibujarse como **línea escalonada** (`stepped`), porque cada valor se mantiene hasta la siguiente lectura.
- El dashboard muestra la **hora de la última lectura** y el estado de conexión (`/api/status`). Que la última lectura sea antigua no implica falla.
- Registra solo los módulos de Chart.js que uses (`Chart.register(...)`) y actualiza o destruye las gráficas correctamente para evitar fugas de memoria.
- Valida los formularios del setup en el cliente (rango 450–2500 L, valores positivos) **y** en la API (Pydantic).
- Muestra estados de **carga, error, sin datos y dispositivo desconectado**.
- **Nunca** pongas datos de ejemplo escritos en el código de los componentes; los datos siempre vienen de la API.
- La interfaz debe ser **intuitiva y reactiva** (adaptable a móvil y escritorio).

### Estilo visual (tema oscuro tipo Ayu)

Estética **elegante, sencilla y poco llamativa**, con paleta **oscura** para no cansar la vista: **grises con acentos morados y azules**. Define los colores como variables CSS (tokens) en un solo archivo y no los repitas en los componentes.

```css
:root {
  /* Base (inspirada en Ayu Mirage/Dark) — ajustar finamente si hace falta */
  --bg:        #1f2430;
  --bg-panel:  #232834;
  --bg-raised: #2a3040;
  --border:    #3d424d;
  --text:      #cccac2;
  --text-dim:  #8a919e;

  /* Acentos */
  --blue:      #73d0ff;
  --purple:    #dfbfff;
  --blue-deep: #5ccfe6;

  /* Estados del nivel */
  --ok:        #87d96c;
  --warn:      #ffcc66;
  --danger:    #f28779;
}
```

- Evita colores saturados o fondos claros; los acentos se usan con moderación (gráficas, estados, elementos activos).
- Usa los mismos tokens en las gráficas de Chart.js (`borderColor`, `backgroundColor`, ejes y rejilla) para mantener la coherencia.
- Cuida el contraste del texto (accesibilidad) y no transmitas información **solo** con color.

## 10. Convenciones de código

- **Python:** PEP 8, type hints en todo el backend, esquemas Pydantic para entrada/salida, formateo con `ruff`/`black`. Lógica de negocio en `services/`, no en los routers.
- **JavaScript/React:** componentes funcionales con hooks, nombres en inglés para código y variables; texto de interfaz en **español**.
- **Simulador y generador:** viven solo en `tools/simulator/` y `tools/generator/`, no se importan entre sí ni desde `backend/app` o `frontend/src`, y su URL base se configura por argumento o variable de entorno.
- **Commits:** mensajes cortos y descriptivos (se sugiere Conventional Commits: `feat:`, `fix:`, `docs:`).
- Comentarios y documentación en **español**.

## 11. Pruebas (solo con datos ficticios)

**Regla principal:** todas las pruebas usan **únicamente datos ficticios**. No se prueban ni se programan componentes físicos. Lo que se prueba es que backend y frontend se comporten correctamente ante lo que enviaría el ESP32 real.

### 11.1 Simulador del ESP32 (`tools/simulator/`)

Es la **única** fuente de datos ficticios "en vivo". Debe comportarse como el hardware descrito en la sección 8:

- Consulta `GET /api/config` en cada ciclo y reacciona cuando cambia `version`.
- Genera un nivel ficticio en litros (consumo, llenado, ruido pequeño) respetando `0 ≤ litros ≤ capacidad`.
- Cada ciclo de 10 s compara con el último valor registrado y solo hace `POST /api/readings` si la diferencia es **mayor a 0.1 L**.
- Envía el JSON **exactamente** como lo hará el ESP32 (payload mínimo, `timestamp` opcional).
- Acepta `--speed` para acelerar el tiempo y `--scenario` para elegir el escenario.

Escenarios mínimos: consumo normal, llenado, nivel estable (solo consultas de config, sin lecturas), cambio de configuración a mitad de ejecución, dispositivo que deja de consultar (desconexión), API caída y reintentos, valores límite (0 L y capacidad máxima), lecturas duplicadas y lecturas sin `timestamp`.

### 11.1.1 Generador de datos ficticios (`tools/generator/`)

Complementa al simulador para **visualizar** la app con datos realistas: el modo `historial` sube días pasados con `timestamp` y el modo `vivo` actúa como el dispositivo en tiempo real. Cumple las mismas reglas que el simulador: mismo contrato, umbral de 0.1 L, ciclo de 10 s, solo contra `agua_sim`, y ningún código suyo en producción.

### 11.2 Pruebas del backend (`backend/tests/`)

- Usa una base de datos de prueba aparte, nunca la de desarrollo ni la de producción.
- **Pruebas de contrato:** construye los payloads **tal como los enviaría el ESP32** (JSON mínimo, números enteros o decimales, sin `timestamp`) y verifica códigos, validaciones y respuestas.
- **Pruebas de estadísticas:** promedio y desviación estándar ponderados por tiempo, máximo y mínimo con series ficticias conocidas.
- **Pruebas de retención:** agregar y luego borrar, idempotencia ante fallos y fecha actual inyectada (sin esperar días reales).
- **Pruebas de estado:** `last_seen` y desconexión tras ~30 s sin consultas de config.

### 11.3 Pruebas del frontend

- Usa fixtures o un servidor de mocks con respuestas ficticias de la API (sección 6).
- Cubre: validación del formulario de setup (rango 450–2500 L), estados de carga/error/sin datos/desconectado y renderizado de las gráficas con series ficticias.

### 11.4 Qué NO se hace en las pruebas

- No se escribe código de firmware ni se simula el sensor, el WiFi o el microcontrolador.
- No se incluyen datos ficticios en código de producción.
- No se apunta el simulador a una base de datos real.

## 12. Límites y cosas que NO debes hacer

- No cambies el **intervalo de 10 s**, el **umbral de 0.1 L**, el **rango de 450–2500 L** ni las opciones de retención sin confirmarlo.
- No muevas el cálculo de litros al backend ni al frontend: el ESP32 calcula y la API recibe litros.
- No programes ni modifiques el firmware ni ningún componente físico (sección 0.3).
- No subas secretos (WiFi, `DATABASE_URL`, tokens) ni archivos `.env` al repositorio.
- No agregues dependencias nuevas pesadas sin justificarlo (el sistema debe seguir siendo **de bajo costo y fácil de integrar**).
- No hagas migraciones destructivas ni borres datos fuera del job de retención.
- No introduzcas diferencias entre lo que hace el simulador y lo que hará el hardware real.
- No modifiques este archivo para justificar un cambio de arquitectura sin dejarlo explícito en el commit.

## 13. Definición de "terminado"

Un cambio está listo cuando:

1. Cumple los requisitos de las secciones 0 y 4 que le apliquen.
2. Pasa lint y pruebas (backend y frontend), todas con datos ficticios.
3. Funciona con el simulador **sin ajustes especiales** y no hay código de simulación en producción.
4. Las migraciones están incluidas y funcionan en una base limpia.
5. La documentación (este archivo, `docs/`) y el simulador reflejan cualquier cambio de contrato o arquitectura.
