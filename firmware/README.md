# Firmware del ESP32 (MicroPython)

Programa del microcontrolador que **mide el nivel con el HC-SR04, calcula los litros restantes y los envía a la API** (AGENTS.md, secciones 4.2, 5 y 8).

- **Placa:** ESP32 DevKit de 38 pines con módulo **ESP32-WROOM-32** (Espressif), 4 MB de flash, sin PSRAM.
- **MicroPython:** **v1.29.0**, variante **`ESP32_GENERIC`** (la genérica, no SPIRAM/D2WD/Unicore/OTA). Trae congelados `requests` y `ntptime`, así que no hay que instalar paquetes en la placa.

## Estructura

| Archivo | Qué hace |
|---|---|
| `boot.py` | Arranque mínimo (silencia logs del sistema). |
| `main.py` | Ciclo de 10 s: config → medición → filtrado → envío; reintentos y watchdog. |
| `settings.example.py` | Plantilla de `settings.py` (WiFi, `API_URL`, pines, `OFFSET_SENSOR_M`, umbral). |
| `lib/calc.py` | Fórmulas de AGENTS.md §5, umbral de envío y validación de la config. **Puro.** |
| `lib/filters.py` | Mediana y media móvil exponencial. **Puro.** |
| `lib/hcsr04.py` | Driver del sensor (`machine.Pin` + `time_pulse_us`). |
| `lib/wifi.py` | Conexión/reconexión WiFi sin bloquear el ciclo. |
| `lib/clock.py` | NTP al arrancar y cada 6 h; hora ISO 8601 UTC solo si sincronizó. |
| `lib/api_client.py` | `GET /api/config` y `POST /api/readings` (sin header `X-Client`). |
| `lib/config_store.py` | Caché de la config en `config.json` (flash). |

## Cableado de referencia

| HC-SR04 | ESP32 (38 pines) | Nota |
|---|---|---|
| VCC | VIN / 5V | El sensor necesita 5 V (alimentar la placa por USB o 5 V). |
| GND | GND | Tierra común. |
| TRIG | GPIO5 | Salida de 3.3 V, suficiente para el HC-SR04. |
| ECHO | GPIO18 | **Divisor de voltaje obligatorio**: ECHO entrega 5 V y el ESP32 tolera 3.3 V. |

Divisor sugerido: ECHO → **1 kΩ** → GPIO18 → **2 kΩ** → GND (≈ 3.3 V en el GPIO).

El sensor va **arriba del contenedor, mirando hacia el agua**, centrado y lejos de paredes o del chorro de llenado. `OFFSET_SENSOR_M` es la distancia del sensor al **nivel máximo** del agua (mídela con el tanque lleno; debe ser ≥ 0.02 m por la zona ciega del sensor).

## Cómo funciona cada ciclo (10 s)

1. Si hay WiFi y no se está esperando un reintento: sincroniza NTP si toca y consulta `GET /api/config`.
   - Config distinta a la actual → la guarda en `config.json`, recalcula el umbral y reinicia el suavizado.
   - `404` → la API no tiene setup: mide pero **no envía** hasta que exista.
   - Sin red → usa la config guardada en flash y sigue midiendo.
2. Toma 7 mediciones separadas 60 ms, descarta timeouts y valores fuera de 2 cm – 4 m, y usa la **mediana**.
3. Calcula los litros (AGENTS.md §5, 343 m/s fija) y los suaviza (EMA, α = 0.3).
4. Si `|litros − último_enviado| > umbral`, hace `POST /api/readings` con `{"liters": x}` y `"timestamp"` si NTP sincronizó. El último enviado solo se actualiza con `201`.
5. Errores de red: espera 2, 4, 8 … hasta 60 s entre intentos, sin dejar de medir.

**Umbral de envío:** `max(min(0.1 L, 0.1 % capacidad), área_m² · CHANGE_THRESHOLD_MM)`. Con 2 mm: Ø 1.1 m → 1.9 L, Ø 0.9 m → 1.3 L, Ø 1.55 m → 3.8 L; en el banco de pruebas, 6 L Ø 0.2 m → 0.063 L. Se usa porque el HC-SR04 tiene ≈ 3 mm de resolución y 0.1 L equivale a ~0.1 mm de agua.

## Puesta en marcha

```bash
cd firmware
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-tools.txt          # esptool, mpremote, mpy-cross
```

1. **Descarga** `ESP32_GENERIC-20260824-v1.29.0.bin` desde <https://micropython.org/download/ESP32_GENERIC/>.
2. **Flashea MicroPython** (solo la primera vez; el puerto suele ser `/dev/ttyUSB0` en Linux, `COMx` en Windows):
   ```bash
   esptool --port /dev/ttyUSB0 erase-flash
   esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 ESP32_GENERIC-20260824-v1.29.0.bin
   ```
   Si falla a la mitad, quita `--baud 460800`. Algunas placas requieren mantener **BOOT** al iniciar el flasheo.
3. **Configura**: `cp settings.example.py settings.py` y edita WiFi, `API_URL` (IP de la PC del backend, p. ej. `http://192.168.1.10:8000`), `OFFSET_SENSOR_M` y, mientras desarrollas, `WATCHDOG = False`.
4. **Copia el programa y reinicia**:
   ```bash
   mpremote connect /dev/ttyUSB0 cp -r lib : + cp boot.py main.py settings.py : + reset
   mpremote connect /dev/ttyUSB0 repl     # log en vivo; Ctrl+C detiene main.py, Ctrl+] sale
   ```
5. **La API debe escuchar en la red local**: `uvicorn app.main:app --host 0.0.0.0 --port 8000` y el firewall de la PC debe permitir el puerto.

### Primera prueba recomendada

1. Levanta una API contra **`agua_sim`** (ver `tools/generator/README.md`) y pon su URL en `API_URL`.
2. Haz el setup en la web con las medidas reales del contenedor.
3. En el REPL deberías ver `[config] v1 …`, `[medición] …` cada 10 s y `[envío] … -> 201`.
4. En la web: "Dispositivo conectado" y la lectura en el panel.
5. Cuando todo funcione, cambia `API_URL` a la API real (`agua_dev`). **No hace falta cambiar nada más.**

### Sin tinaco: banco de pruebas

Para probar con un recipiente de **0.5 a 6 L** se usa una instancia aparte de la API con el perfil `banco` (puerto 8002, base `agua_banco`). El firmware es el mismo: solo cambia `API_URL`. Guía completa para Windows: [`docs/banco-de-pruebas.md`](../docs/banco-de-pruebas.md).

### Log esperado

```
== Nivel del agua | API http://192.168.1.10:8000 | ciclo 10 s ==
[wifi] conectado: 192.168.1.50
[ntp] hora UTC: 2026-11-29T03:10:00Z
[config] v1: 1100 L, Ø 1.100 m, h 1.400 m | umbral 1.90 L
[medición] 742.31 L (67.5 %) | d=0.631 m | válidas 7/7
[envío] 742.31 -> 201
```

| Mensaje | Causa probable |
|---|---|
| `sin lecturas válidas del sensor` | Cableado de TRIG/ECHO, falta de 5 V en VCC, divisor mal conectado o distancia fuera de 2 cm – 4 m. |
| `la API aún no tiene configuración` | Falta el setup en la web. |
| `API no disponible (...)` | IP/puerto de `API_URL`, uvicorn sin `--host 0.0.0.0`, firewall o WiFi. |
| `[ntp] sin sincronizar` | Sin salida a internet: se envía sin `timestamp` y la API usa su hora (válido). |

## Pruebas en la PC

Solo de funciones puras (AGENTS.md §11.3.1); no se simula el sensor ni la WiFi:

```bash
python -m unittest discover -s tests -v
for f in boot.py main.py lib/*.py; do mpy-cross -march=xtensawin -o /tmp/x.mpy "$f"; done   # sintaxis MicroPython
```
