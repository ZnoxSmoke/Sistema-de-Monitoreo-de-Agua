# Programa principal del ESP32 (MicroPython v1.29.0, ESP32_GENERIC).
#
# Cada 10 s: consulta la config de la API, mide con el HC-SR04, calcula los litros
# restantes (AGENTS.md, sección 5) y, si el cambio supera el umbral de envío
# (sección 4.2), los manda a la API. Si falla la red, sigue midiendo y reintenta con
# espera acotada.

import gc
import sys
import time

import calc
import config_store
import machine
from api_client import ApiClient, NetworkError
from clock import Clock
from filters import Ema, median
from hcsr04 import HCSR04
from wifi import Wifi

# Constantes acordadas (no cambiar sin confirmarlo; ver AGENTS.md, sección 12).
CYCLE_MS = 10000  # Intervalo de medición.
SAMPLES_PER_CYCLE = 7  # Disparos del sensor por ciclo (se usa la mediana).
SAMPLE_INTERVAL_MS = 60  # Separación mínima entre disparos según la hoja de datos.
EMA_ALPHA = 1.0  # Suavizado de los litros.

MIN_BACKOFF_MS = 2000
MAX_BACKOFF_MS = 60000
BOOT_WIFI_WAIT_MS = 15000
WDT_TIMEOUT_MS = 60000  # Mayor que el peor caso de un ciclo (HTTP + NTP + mediciones).

# Valores por defecto de settings.py (None = obligatorio).
DEFAULT_SETTINGS = {
    "WIFI_SSID": "INFINITUM5449",
    "WIFI_PASSWORD": "5mgjkj5Xku",
    "API_URL": "192.168.1.80:8002",
    "OFFSET_SENSOR_M": 0.03,
    "TRIG_PIN": 5,
    "ECHO_PIN": 18,
    "CHANGE_THRESHOLD_MM": 2.0,
    "NTP_HOST": "pool.ntp.org",
    "HTTP_TIMEOUT_S": 5,
    "WATCHDOG": False,
    "DEBUG": True,
}


def log(*parts):
    print(*parts)


def load_settings():
    try:
        import settings
    except ImportError:
        log("[error] Falta settings.py: copia settings.example.py, edítalo y súbelo a la placa.")
        return None
    values = {}
    missing = []
    for key, default in DEFAULT_SETTINGS.items():
        value = getattr(settings, key, default)
        if value is None:
            missing.append(key)
        values[key] = value
    if missing:
        log("[error] Faltan valores en settings.py:", ", ".join(missing))
        return None
    if values["CHANGE_THRESHOLD_MM"] <= 0 or values["OFFSET_SENSOR_M"] < 0:
        log("[error] CHANGE_THRESHOLD_MM debe ser > 0 y OFFSET_SENSOR_M ≥ 0")
        return None
    return values


class Device:
    def __init__(self, settings):
        self.s = settings
        self.sensor = HCSR04(settings["TRIG_PIN"], settings["ECHO_PIN"])
        self.wifi = Wifi(settings["WIFI_SSID"], settings["WIFI_PASSWORD"])
        self.clock = Clock(settings["NTP_HOST"])
        self.api = ApiClient(settings["API_URL"], settings["HTTP_TIMEOUT_S"])
        self.ema = Ema(EMA_ALPHA)
        self.config = None
        self.threshold_l = None
        self.api_has_config = False  # La API confirmó que existe config (200).
        self.last_sent = None  # Último valor aceptado por la API (201).
        self.backoff_ms = 0
        self.retry_at = None
        self._warned_no_config = False

        cached = config_store.load()
        if cached is not None:
            self.apply_config(cached, save=False)
            log("[config] cargada de flash (v{})".format(cached["version"]))

    # ------------------------------------------------------------ config
    def apply_config(self, config, save=True):
        """Aplica una config nueva: recalcula el umbral y reinicia el filtrado."""
        self.config = config
        self.threshold_l = calc.change_threshold_l(
            config["diameter_m"], self.s["CHANGE_THRESHOLD_MM"], config["capacity_l"]
        )
        self.ema.reset()
        self.last_sent = None  # La nueva geometría cambia los litros: se reenvía el valor.
        if save and not config_store.save(config):
            log("[config] no se pudo guardar en flash")
        log(
            "[config] v{}: {:g} L, Ø {:.3f} m, h {:.3f} m | umbral {:.3f} L".format(
                config["version"],
                config["capacity_l"],
                config["diameter_m"],
                config["height_m"],
                self.threshold_l,
            )
        )

    def poll_config(self):
        status, data = self.api.get_config()
        if status == 200:
            config = calc.parse_config(data)
            if config is None:
                log("[config] respuesta inválida de la API:", data)
                return
            self.api_has_config = True
            self._warned_no_config = False
            if config != self.config:
                self.apply_config(config)
        elif status == 404:
            self.api_has_config = False
            if not self._warned_no_config:
                log("[config] la API aún no tiene configuración: haz el setup en la web")
                self._warned_no_config = True
        else:
            log("[config] respuesta inesperada:", status)

    # --------------------------------------------------------------- red
    def network_allowed(self):
        if self.retry_at is None:
            return True
        return time.ticks_diff(time.ticks_ms(), self.retry_at) >= 0

    def network_failed(self, error):
        self.backoff_ms = min(MAX_BACKOFF_MS, max(MIN_BACKOFF_MS, self.backoff_ms * 2))
        self.retry_at = time.ticks_add(time.ticks_ms(), self.backoff_ms)
        log(f"[red] API no disponible ({error}); reintento en {self.backoff_ms // 1000} s")

    def network_ok(self):
        if self.backoff_ms:
            log("[red] conexión con la API recuperada")
        self.backoff_ms = 0
        self.retry_at = None

    # ---------------------------------------------------------- medición
    def measure(self):
        """Devuelve `(litros_suavizados, distancia_m, válidas)` o None si no hubo medición."""
        distances = self.sensor.sample_distances_m(SAMPLES_PER_CYCLE, SAMPLE_INTERVAL_MS)
        if not distances:
            return None
        distance = median(distances)
        liters = calc.liters_remaining(distance, self.config, self.s["OFFSET_SENSOR_M"])
        return self.ema.update(liters), distance, len(distances)

    # ------------------------------------------------------------- ciclo
    def cycle(self):
        online = self.wifi.ensure() and self.network_allowed()
        if online:
            self.clock.maybe_sync()
            try:
                self.poll_config()
                self.network_ok()
            except NetworkError as error:
                self.network_failed(error)
                online = False

        if self.config is None:
            log("[medición] sin configuración todavía; no se mide")
            return

        result = self.measure()
        if result is None:
            log("[medición] sin lecturas válidas del sensor (revisa cableado y distancia)")
            return
        liters, distance, valid = result
        if self.s["DEBUG"]:
            log(
                "[medición] {:.3f} L ({:.1f} %) | d={:.3f} m | válidas {}/{}".format(
                    liters,
                    calc.percentage(liters, self.config["capacity_l"]),
                    distance,
                    valid,
                    SAMPLES_PER_CYCLE,
                )
            )

        if not (online and self.api_has_config):
            return
        if not calc.should_send(liters, self.last_sent, self.threshold_l):
            # Forzar envío en los extremos (0 % y 100 %) aunque el cambio no supere
            # el umbral de envío (AGENTS.md, sección 4.2). Solo si el valor difiere
            # del último enviado, para no repetir el mismo límite cada ciclo.
            if not calc.at_limit(liters, self.config["capacity_l"]):
                return
            if self.last_sent is not None and liters == self.last_sent:
                return
        try:
            status = self.api.post_reading(liters, self.clock.iso_utc())
        except NetworkError as error:
            self.network_failed(error)
            return
        if status == 201:
            self.last_sent = round(liters, 3)
            log(f"[envío] {self.last_sent:.3f} L -> 201")
        else:
            log("[envío] lectura rechazada:", status)


def run():
    settings = load_settings()
    if settings is None:
        return
    log("== Nivel del agua | API {} | ciclo {} s ==".format(settings["API_URL"], CYCLE_MS // 1000))
    device = Device(settings)
    device.wifi.wait(BOOT_WIFI_WAIT_MS)
    wdt = machine.WDT(timeout=WDT_TIMEOUT_MS) if settings["WATCHDOG"] else None

    next_cycle = time.ticks_ms()
    while True:
        try:
            device.cycle()
        except KeyboardInterrupt:
            raise
        except Exception as error:  # Un fallo puntual no detiene el ciclo de medición.
            log("[error] en el ciclo:")
            sys.print_exception(error)
        if wdt is not None:
            wdt.feed()
        gc.collect()
        next_cycle = time.ticks_add(next_cycle, CYCLE_MS)
        delay = time.ticks_diff(next_cycle, time.ticks_ms())
        if delay < 0:  # El ciclo tardó más de 10 s: se reprograma desde ahora.
            next_cycle = time.ticks_ms()
            delay = 0
        time.sleep_ms(delay)


try:
    run()
except KeyboardInterrupt:
    log("Detenido (Ctrl+C). Con WATCHDOG = True la placa se reiniciará en ≤ 60 s.")
except Exception as error:
    log("[fatal] reinicio en 10 s:")
    sys.print_exception(error)
    time.sleep(10)
    machine.reset()
