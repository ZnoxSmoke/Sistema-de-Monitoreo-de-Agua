# Cliente de la API (contrato de AGENTS.md, sección 6). Solo MicroPython.
#
# El dispositivo NO envía el header `X-Client`: así la API registra su `last_seen`.

try:
    import requests
except ImportError:  # Firmwares antiguos
    import urequests as requests


class NetworkError(Exception):
    """La API no respondió (sin red, caída o tiempo de espera agotado)."""


class ApiClient:
    def __init__(self, base_url, timeout_s=5):
        self._base = base_url.rstrip("/")
        self._timeout = timeout_s

    def _request(self, method, path, payload=None):
        try:
            response = requests.request(
                method, self._base + path, json=payload, timeout=self._timeout
            )
        except (OSError, ValueError) as error:
            raise NetworkError(str(error)) from error
        try:
            status = response.status_code
            data = None
            if status in (200, 201):
                try:
                    data = response.json()
                except ValueError:
                    data = None
            return status, data
        except OSError as error:
            raise NetworkError(str(error)) from error
        finally:
            response.close()

    def get_config(self):
        """Devuelve `(status, config | None)`. 200 = config; 404 = aún sin setup."""
        return self._request("GET", "/api/config")

    def post_reading(self, liters, timestamp=None):
        """Envía `{"liters": x, "timestamp"?: ISO}`. Devuelve el código HTTP (201 = aceptada)."""
        # 3 decimales (1 mL): necesarios para recipientes pequeños del banco de pruebas.
        payload = {"liters": round(liters, 3)}
        if timestamp:
            payload["timestamp"] = timestamp
        status, _ = self._request("POST", "/api/readings", payload)
        return status
