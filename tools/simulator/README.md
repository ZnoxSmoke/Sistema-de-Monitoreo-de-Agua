# Simulador del ESP32

Genera **datos ficticios** y habla con la API exactamente como lo hará el ESP32 real (AGENTS.md, secciones 0.4, 8 y 11.1). Solo usa la biblioteca estándar de Python y no importa nada del backend ni del frontend.

> Apunta el simulador a una API conectada a la base **`agua_sim`**, nunca a la base que usará el hardware real (ver AGENTS.md, sección 3).

```bash
python esp32_simulator.py --api http://localhost:8000 --scenario consumo_normal --speed 10
# o bien
SIMULATOR_API_URL=http://localhost:8000 python esp32_simulator.py --scenario llenado
```

| Opción | Descripción |
|---|---|
| `--api` | URL base de la API (por defecto `$SIMULATOR_API_URL` o `http://localhost:8000`). |
| `--scenario` | Escenario (ver tabla). |
| `--speed` | Factor de aceleración: `10` = un ciclo de 10 s cada 1 s real. |
| `--cycles` | Número de ciclos (0 = infinito). |
| `--timestamp` | Envía `timestamp` (dispositivo con hora NTP). Por defecto solo envía `liters`. |
| `--offline-seconds` | Segundos reales sin comunicación en el escenario `desconexion` (45 por defecto). |
| `--threshold-mm` | Umbral de envío en mm de agua (2 por defecto, igual que `CHANGE_THRESHOLD_MM` del firmware). |
| `--seed` | Semilla para repetir la misma serie. |

| Escenario | Qué prueba |
|---|---|
| `consumo_normal` | Eventos aleatorios de consumo y rellenado al bajar del 20 %. |
| `llenado` | Llenado continuo hasta la capacidad. |
| `estable` | Ruido < 0.1 L: solo consultas de config, sin lecturas. |
| `cambio_config` | En el ciclo 20, un "usuario" hace `PUT /api/config` (con `X-Client: web`, igual que el frontend) y el dispositivo detecta la nueva `version`. |
| `desconexion` | En el ciclo 15 deja de comunicarse `--offline-seconds` segundos. El dashboard debe mostrar "desconectado". |
| `api_caida` | Entre los ciclos 30 y 45 la API no responde. Reintenta con espera acotada (2 → 60 s) sin detener la medición. |
| `limites` | Vacía hasta 0 L, se mantiene, llena hasta la capacidad y se mantiene. |
| `duplicados` | Envía cada lectura dos veces con el mismo `timestamp`. La API devuelve el mismo `id`. |
| `sin_timestamp` | Solo envía `liters`, aunque se pase `--timestamp`. |

Comportamiento en cada ciclo de 10 s simulados:

1. Consulta `GET /api/config`. Si cambió `version`, recalcula manteniendo el porcentaje de llenado.
2. Mide: nivel ficticio más un ruido pequeño (< 0.1 L), acotado entre 0 y la capacidad.
3. Si `|medido − último registrado| > umbral`, hace `POST /api/readings` con `{"liters": …}`. El umbral es el mismo del firmware: `max(0.1 L, área_m² · mm)`, calculado con el `diameter_m` de la config. El último valor registrado solo se actualiza si la API responde `201`.
