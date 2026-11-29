# Conexión WiFi sin bloquear el ciclo de medición (solo MicroPython).

import time

import network

# Tiempo mínimo entre intentos de conexión mientras la red no responde.
RETRY_MS = 15000


class Wifi:
    def __init__(self, ssid, password):
        self._ssid = ssid
        self._password = password
        self._wlan = network.WLAN(network.STA_IF)
        self._wlan.active(True)
        self._last_attempt = None
        self._was_connected = False

    def ensure(self):
        """Devuelve True si hay conexión; si no, lanza un intento (sin esperar) cada RETRY_MS."""
        if self._wlan.isconnected():
            if not self._was_connected:
                print("[wifi] conectado:", self._wlan.ifconfig()[0])
                self._was_connected = True
            return True
        if self._was_connected:
            print("[wifi] conexión perdida")
            self._was_connected = False
        now = time.ticks_ms()
        if self._last_attempt is None or time.ticks_diff(now, self._last_attempt) >= RETRY_MS:
            self._last_attempt = now
            print("[wifi] conectando a", self._ssid)
            # MicroPython no incluye contextlib, así que no se usa contextlib.suppress.
            try:  # noqa: SIM105
                self._wlan.disconnect()
            except OSError:
                pass
            self._wlan.connect(self._ssid, self._password)
        return False

    def wait(self, timeout_ms):
        """Espera la conexión al arrancar, como máximo `timeout_ms`."""
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
            if self.ensure():
                return True
            time.sleep_ms(250)
        return False
