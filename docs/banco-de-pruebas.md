# Banco de pruebas con recipientes pequeños (Windows)

Guía para probar el ESP32 **sin un tinaco real**, con un recipiente de **0.5 a 6 L**. Se levanta una instancia **aparte** de la app con el perfil `banco` y su propia base (`agua_banco`). La instalación real (450–2500 L, `agua_dev`) no cambia.

| | Instancia real | Banco de pruebas |
|---|---|---|
| Perfil (`CAPACITY_PROFILE`) | `real` (por defecto) | `banco` |
| Capacidad aceptada | 450–2500 L | 0.5–6 L |
| Base de datos | `agua_dev` | `agua_banco` |
| API / web | `:8000` / `:5173` | **`:8002` / `:5175`** |

El firmware **no cambia**: solo se apunta `API_URL` al puerto 8002.

## 1. Elegir y montar el recipiente

- **Diámetro ≥ 10–12 cm** (mejor una cubeta o un bote ancho que una botella). El haz del HC-SR04 se abre ~15° y en recipientes angostos rebota en las paredes.
- Paredes lo más **verticales** posible: el cálculo asume un cilindro.
- Sensor **centrado, mirando hacia abajo** y al menos **3 cm por encima del nivel máximo** del agua.
- Mide con una regla (en metros):
  - **Diámetro interior** del recipiente → setup.
  - **Altura útil** (del fondo al nivel máximo que vas a llenar) → setup.
  - **Distancia del sensor al nivel máximo** → `OFFSET_SENSOR_M` en `settings.py` (≥ 0.03).
- **Capacidad** para el setup: `π · (diámetro/2)² · altura · 1000`. Ejemplo: Ø 0.20 m, altura 0.19 m → **5.97 L**. Si usas la capacidad que marca el envase y difiere > 10 %, la web te avisará (no bloquea).

Precisión esperada: el HC-SR04 resuelve ≈ 3 mm. En un recipiente de Ø 20 cm eso son ≈ 0.09 L; en uno de Ø 10 cm, ≈ 0.02 L.

## 2. Actualizar el proyecto (una vez por cambio de código)

Con el código nuevo copiado o descargado en la PC:

```powershell
# Base de datos (Docker Desktop abierto)
docker compose up -d
docker exec agua-db psql -U agua -d agua_dev -c "CREATE DATABASE agua_banco OWNER agua;"   # solo la primera vez

# Migraciones de la base real (la 0002 solo amplía el CHECK; no borra nada)
cd backend
.venv\Scripts\activate
alembic upgrade head
```

> Si `CREATE DATABASE` responde "already exists", la base ya estaba creada: continúa.

## 3. Levantar la API del banco (terminal 1)

```powershell
cd backend
.venv\Scripts\activate
$env:DATABASE_URL = "postgresql+psycopg://agua:agua_dev_pass@localhost:5433/agua_banco"
$env:CAPACITY_PROFILE = "banco"
$env:CORS_ORIGINS = "http://localhost:5175"
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8002
```

Debe decir `Uvicorn running on http://0.0.0.0:8002`. Comprueba `http://localhost:8002/api/limits`: tiene que responder `{"profile":"banco","capacity_min_l":0.5,"capacity_max_l":6.0}`.

> Las variables `$env:` solo valen en esa ventana de PowerShell. Si la cierras, repítelas. Nunca uses `CAPACITY_PROFILE=banco` con la base `agua_dev`.

## 4. Levantar la web del banco (terminal 2)

```powershell
cd frontend
$env:VITE_API_PROXY_TARGET = "http://localhost:8002"
npx vite --port 5175 --bypass-lock
```

Abre `http://localhost:5175`. En el encabezado debe verse la etiqueta **"Banco de pruebas"**.

## 5. Firewall (solo la primera vez)

PowerShell **como administrador**:

```powershell
Set-NetConnectionProfile -InterfaceAlias "Wi-Fi" -NetworkCategory Private
New-NetFirewallRule -DisplayName "API banco de pruebas 8002" -Direction Inbound -Protocol TCP -LocalPort 8002 -Action Allow -Profile Private
```

Prueba desde el celular (misma WiFi): `http://<IP-de-la-PC>:8002/docs` debe abrir. La IP sale de `ipconfig` (p. ej. `192.168.1.80`).

## 6. Setup del recipiente

En `http://localhost:5175/setup` captura la capacidad (0.5–6 L), el diámetro y la altura medidos en el paso 1. La retención puede quedarse en 3 días / 2 semanas.

## 7. Configurar el ESP32 (Thonny)

En `settings.py`:

```python
API_URL = "http://192.168.1.80:8002"   # IP de la PC + puerto del banco
OFFSET_SENSOR_M = 0.03                 # distancia medida del sensor al nivel máximo
WATCHDOG = False                       # mientras pruebas con Thonny
```

Sube `settings.py` (y `lib/`, `main.py` si cambiaron) y presiona **Ctrl+D**. Log esperado:

```
[config] v1: 5.97 L, Ø 0.200 m, h 0.190 m | umbral 0.063 L
[medición] 2.986 L (50.0 %) | d=0.125 m | válidas 7/7
[envío] 2.986 L -> 201
```

El **umbral** del banco es `max(min(0.1 L, 0.1 % capacidad), área · 2 mm)`: ≈ 0.063 L en un recipiente de Ø 20 cm, ≈ 0.010 L en uno de Ø 8 cm. Es decir, se envía una lectura cuando el agua sube o baja unos 2 mm.

## 8. Pruebas sugeridas

| Prueba | Qué esperar |
|---|---|
| Recipiente vacío | ≈ 0 L (0 %). |
| Llenar a la mitad de la altura útil | ≈ 50 % de la capacidad. |
| Lleno hasta el nivel máximo | ≈ 100 %. |
| Agua quieta | Sin envíos nuevos (solo `[medición]` en el log). |
| Vaciar con un vaso poco a poco | Envíos escalonados; la gráfica baja en escalones. |
| Desconectar el ESP32 | "Dispositivo desconectado" en ≈ 30 s. |

Si los litros salen desplazados de forma constante, revisa `OFFSET_SENSOR_M` y la altura útil del setup; si saltan mucho, el sensor no está perpendicular o hay eco en las paredes.

## 9. Volver a la instalación real

Cambia `API_URL` al puerto **8000** (instancia real) y sube `settings.py`. Los datos del banco quedan solo en `agua_banco`.
