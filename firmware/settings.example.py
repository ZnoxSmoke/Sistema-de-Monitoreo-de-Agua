# Plantilla de configuración del dispositivo.
#
# Copia este archivo como `settings.py`, edítalo y súbelo a la placa junto con el resto.
# `settings.py` contiene credenciales: NO se sube al repositorio (está en .gitignore).

# --- Red ---
WIFI_SSID = "Extender_CE1465"
WIFI_PASSWORD = "LibroCasa2026"

# URL base de la API. Usa la IP de la máquina del backend (evita depender del DNS).
# Lo único que cambia entre la API de pruebas (agua_sim) y la real (agua_dev).
API_URL = "http://127.0.0.1:8000"
HTTP_TIMEOUT_S = 5

# --- Instalación física ---
# Distancia (m) entre el sensor y el nivel máximo del agua (AGENTS.md, sección 5).
# Mídela con el contenedor lleno; el HC-SR04 no mide por debajo de 0.02 m.
OFFSET_SENSOR_M = 0.05

# Pines del HC-SR04 en la placa ESP32 de 38 pines (AGENTS.md, sección 8).
# ECHO entrega 5 V: conéctalo con divisor de voltaje (p. ej. 1 kΩ / 2 kΩ).
TRIG_PIN = 5
ECHO_PIN = 18

# --- Envío ---
# Umbral de envío en mm de altura de agua: umbral_L = max(0.1, área_m² · mm).
CHANGE_THRESHOLD_MM = 2.0

# Rechazo de picos del HC-SR04: se descarta cualquier eco que se desvíe más
# de SPIKE_REJECT_PCT (fracción, ej. 0.05 = 5 %) de la mediana preliminar.
# Usar un porcentaje hace el filtro adaptativo al tamaño del contenedor.
SPIKE_REJECT_PCT = 0.05

# --- Hora ---
NTP_HOST = "pool.ntp.org"

# --- Depuración ---
# Con WATCHDOG = True la placa se reinicia sola si se cuelga (también tras Ctrl+C en el
# REPL). Ponlo en False mientras desarrollas con mpremote.
WATCHDOG = True
DEBUG = True  # Imprime cada medición en el puerto serie.
