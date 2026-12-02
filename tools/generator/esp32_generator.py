#!/usr/bin/env python3
"""Generador de datos ficticios del ESP32 para desarrollo.

Módulo independiente: no importa nada del backend, del frontend ni del simulador, y solo
usa la biblioteca estándar. Habla con la API usando el mismo contrato que el ESP32 real
(AGENTS.md, secciones 6 y 8): `GET /api/config` y `POST /api/readings` con
`{"liters": ..., "timestamp"?: ...}`, enviando una lectura solo si el cambio supera el umbral
de envío del firmware (AGENTS.md, sección 4.2): `max(0.1 L, área_m² · mm)`, 2 mm por defecto.

Modos:

- `historial`: genera días pasados de lecturas con un patrón doméstico (consumo por la
  mañana/tarde/noche, bombeo nocturno y rellenado al bajar del 30 %) y las envía con
  `timestamp`, como un ESP32 con hora NTP que sube lecturas guardadas. Es idempotente:
  con la misma `--seed` y el mismo rango, la API descarta los duplicados.
- `vivo`: se comporta como el dispositivo en tiempo real (ciclo de 10 s, consulta la
  config en cada ciclo y envía cambios sin `timestamp`), continuando el nivel actual.

Ejemplos:
    python esp32_generator.py historial --api http://localhost:8001 --days 12
    python esp32_generator.py vivo --api http://localhost:8001
"""

from __future__ import annotations

import argparse
import http.client
import json
import math
import os
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

CYCLE_SECONDS = 10  # Intervalo de medición del ESP32 (no cambiar sin acuerdo).
MIN_THRESHOLD_L = 0.1  # Umbral mínimo de envío (igual que el firmware; no cambiar sin acuerdo).
DEFAULT_THRESHOLD_MM = 2.0  # mm de altura de agua (igual que CHANGE_THRESHOLD_MM del firmware).
NOISE_L = 0.04  # Ruido de medición ficticio en tinacos (en recipientes pequeños se reduce).
WEB_HEADERS = {"X-Client": "web"}  # Solo para lecturas auxiliares (no cuentan como el dispositivo).

# Probabilidad de que empiece un uso de agua en un ciclo de 10 s, por hora local.
USAGE_PROFILE = {
    **dict.fromkeys(range(0, 6), 0.0004),
    **dict.fromkeys(range(6, 9), 0.0075),  # duchas y desayuno
    **dict.fromkeys(range(9, 12), 0.0015),
    **dict.fromkeys(range(12, 15), 0.0037),  # comida, trastes
    **dict.fromkeys(range(15, 19), 0.0012),
    **dict.fromkeys(range(19, 22), 0.0065),  # cena, duchas, lavadora
    **dict.fromkeys(range(22, 24), 0.0010),
}
PUMP_RATE_LPS = 0.35  # Llenado por bomba / suministro (≈ 21 L/min).
REFILL_BELOW = 0.30  # Rellenado automático al bajar de este porcentaje...
REFILL_UNTIL = 0.95  # ...hasta este porcentaje.
NIGHT_PUMP_HOUR = 3  # Bombeo nocturno si el nivel está por debajo de NIGHT_PUMP_BELOW.
NIGHT_PUMP_BELOW = 0.70


def change_threshold_l(diameter_m: float, threshold_mm: float, capacity_l: float) -> float:
    """Misma regla que `firmware/lib/calc.py`: max(min(0.1 L, 0.1 % cap.), área_m² · mm)."""
    floor = min(MIN_THRESHOLD_L, capacity_l * 0.001)
    return max(floor, math.pi * (diameter_m / 2) ** 2 * threshold_mm)


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


# ------------------------------------------------------------------- HTTP


class NetworkError(Exception):
    """La API no respondió."""


class ApiClient:
    """Cliente HTTP mínimo con conexión persistente (stdlib)."""

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        parts = urlsplit(base_url.rstrip("/"))
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise SystemExit(f"URL de API no válida: {base_url}")
        self.base_url = base_url.rstrip("/")
        self._https = parts.scheme == "https"
        self._host = parts.hostname
        self._port = parts.port
        self._prefix = parts.path
        self._timeout = timeout
        self._conn: http.client.HTTPConnection | None = None

    def _connection(self) -> http.client.HTTPConnection:
        if self._conn is None:
            cls = http.client.HTTPSConnection if self._https else http.client.HTTPConnection
            self._conn = cls(self._host, self._port, timeout=self._timeout)
        return self._conn

    def request(
        self, method: str, path: str, body: dict | None = None, headers: dict | None = None
    ) -> tuple[int, object]:
        payload = json.dumps(body, separators=(",", ":")).encode() if body is not None else None
        all_headers = {"Content-Type": "application/json"} if payload is not None else {}
        all_headers.update(headers or {})
        for attempt in range(2):  # Reintenta una vez si la conexión persistente se cerró.
            try:
                conn = self._connection()
                conn.request(method, self._prefix + path, body=payload, headers=all_headers)
                response = conn.getresponse()
                raw = response.read()
                try:
                    data = json.loads(raw) if raw else None
                except ValueError:
                    data = None
                return response.status, data
            except (OSError, http.client.HTTPException) as error:
                self.close()
                if attempt == 1:
                    raise NetworkError(str(error)) from error
        raise AssertionError("inalcanzable")

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # Endpoints del contrato -------------------------------------------------
    def get_config(self, as_device: bool = True) -> dict | None:
        status, data = self.request(
            "GET", "/api/config", headers=None if as_device else WEB_HEADERS
        )
        if status == 404:
            return None
        if status != 200 or not isinstance(data, dict):
            raise SystemExit(f"Respuesta inesperada de /api/config: {status} {data}")
        return data

    def post_reading(self, liters: float, timestamp: datetime | None = None) -> int:
        body: dict = {"liters": round(liters, 2)}
        if timestamp is not None:
            body["timestamp"] = timestamp.astimezone(UTC).isoformat(timespec="seconds")
        status, data = self.request("POST", "/api/readings", body)
        if status != 201:
            raise SystemExit(f"Lectura rechazada ({status}): {data}")
        return int(data["id"]) if isinstance(data, dict) else -1

    def latest_liters(self) -> float | None:
        """Último nivel registrado (lectura auxiliar del generador, como cliente web)."""
        status, data = self.request("GET", "/api/readings/latest", headers=WEB_HEADERS)
        if status == 200 and isinstance(data, dict):
            return float(data["liters"])
        return None


# ---------------------------------------------------------- modelo de agua


@dataclass
class WaterModel:
    """Nivel ficticio de un contenedor doméstico, en litros."""

    capacity: float
    level: float
    rng: random.Random
    use_rate: float = 0.0  # L/s del uso en curso
    use_left: int = 0  # ciclos restantes del uso en curso
    pumping: bool = False
    pump_enabled: bool = True  # Se desactiva mientras se ajusta el nivel final del historial.
    last_night_pump: str = ""
    state: dict = field(default_factory=dict)

    def step(self, local_moment: datetime) -> float:
        """Avanza un ciclo de 10 s y devuelve el nivel real ficticio."""
        hour = local_moment.hour
        weekend = local_moment.weekday() >= 5

        # Usos de agua (duchas, lavabo, lavadora...).
        if self.use_left <= 0:
            probability = USAGE_PROFILE[hour] * (1.2 if weekend else 1.0)
            if self.rng.random() < probability:
                minutes = min(self.rng.expovariate(1 / 3.0), 20.0)
                self.use_left = max(3, round(minutes * 60 / CYCLE_SECONDS))
                self.use_rate = self.rng.uniform(0.04, 0.20)
        if self.use_left > 0:
            self.level -= self.use_rate * CYCLE_SECONDS
            self.use_left -= 1

        # Bomba: rellenado al bajar del 30 % y bombeo nocturno.
        day_key = local_moment.strftime("%Y-%m-%d")
        if not self.pump_enabled:
            self.pumping = False
        elif self.level < REFILL_BELOW * self.capacity:
            self.pumping = True
        if (
            self.pump_enabled
            and hour == NIGHT_PUMP_HOUR
            and self.last_night_pump != day_key
            and self.level < NIGHT_PUMP_BELOW * self.capacity
        ):
            self.pumping = True
            self.last_night_pump = day_key
        if self.pumping:
            self.level += PUMP_RATE_LPS * CYCLE_SECONDS
            if self.level >= REFILL_UNTIL * self.capacity:
                self.pumping = False

        self.level = min(max(self.level, 0.0), self.capacity)
        return self.level

    def rescale(self, new_capacity: float) -> None:
        """El ESP32 recalcula con nuevas medidas: se conserva la fracción de llenado."""
        fraction = self.level / self.capacity if self.capacity else 0.7
        self.capacity = new_capacity
        self.level = fraction * new_capacity

    def measure(self, threshold_l: float = 1.0) -> float:
        # Siempre menos de la mitad del umbral: el ruido solo nunca provoca un envío.
        amplitude = min(NOISE_L, threshold_l * 0.4)
        noise = self.rng.uniform(-amplitude, amplitude)
        return min(max(self.level + noise, 0.0), self.capacity)


def require_config(api: ApiClient) -> dict:
    config = api.get_config(as_device=False)
    if config is None:
        raise SystemExit(
            "La API no tiene configuración. Haz el setup en la web (/setup) antes de generar."
        )
    return config


# ---------------------------------------------------------------- historial


def run_history(args: argparse.Namespace) -> int:
    api = ApiClient(args.api)
    config = require_config(api)
    capacity = float(config["capacity_l"])
    threshold_l = change_threshold_l(
        float(config["diameter_m"]), args.threshold_mm, float(config["capacity_l"])
    )
    now = datetime.now(UTC)
    until = (datetime.fromisoformat(args.until).astimezone(UTC) if args.until else now).replace(
        microsecond=0
    )
    if until > now:
        raise SystemExit("--until no puede estar en el futuro (la API usaría la hora actual).")
    start = until - timedelta(days=args.days)
    rng = random.Random(args.seed)
    model = WaterModel(capacity=capacity, level=capacity * args.start_percent / 100, rng=rng)

    steer_cycles = round(args.steer_hours * 3600 / CYCLE_SECONDS) if args.end_liters else 0
    total_cycles = int((until - start).total_seconds() // CYCLE_SECONDS)
    log(
        f"Historial -> {api.base_url} | {start:%Y-%m-%d %H:%M} a {until:%Y-%m-%d %H:%M} UTC | "
        f"capacidad {capacity:.0f} L | umbral {threshold_l:.2f} L | semilla {args.seed}"
    )

    last_sent: float | None = None
    sent = 0
    current_day = None
    for cycle in range(total_cycles + 1):
        moment = start + timedelta(seconds=cycle * CYCLE_SECONDS)
        remaining = total_cycles - cycle
        steering = args.end_liters is not None and remaining < steer_cycles
        # Mientras se ajusta el nivel final, la bomba no debe competir con el ajuste.
        model.pump_enabled = not steering
        model.step(moment.astimezone())
        if steering:
            # Últimas horas: acerca el nivel gradualmente al valor final pedido.
            target = min(max(args.end_liters, 0.0), capacity)
            model.level += (target - model.level) / max(remaining, 1)
        measured = model.measure(threshold_l)
        if last_sent is None or abs(measured - last_sent) > threshold_l:
            send = True
        else:
            # Forzar envío en los extremos (0 % y 100 %) aunque el cambio no supere
            # el umbral de envío (AGENTS.md, sección 4.2), solo si difiere del último.
            cap = float(config["capacity_l"])
            send = (measured <= 0.0 or measured >= cap) and (
                last_sent is None or measured != last_sent
            )
        if send:
            api.post_reading(measured, timestamp=moment)
            last_sent = round(measured, 2)
            sent += 1
        day = moment.astimezone().date()
        if day != current_day:
            current_day = day
            log(f"  {day} | nivel {model.level:7.1f} L | lecturas enviadas: {sent}")
    api.close()
    log(f"Listo: {sent} lecturas enviadas (nivel final {model.level:.1f} L).")
    return 0


# --------------------------------------------------------------------- vivo


def run_live(args: argparse.Namespace) -> int:
    api = ApiClient(args.api)
    rng = random.Random(args.seed)
    model: WaterModel | None = None
    version = None
    threshold_l = MIN_THRESHOLD_L
    last_sent: float | None = None
    backoff = 0.0
    sim_clock = datetime.now().astimezone()
    interval = CYCLE_SECONDS / args.speed
    log(f"Vivo -> {api.base_url} | ciclo {interval:.2f} s (Ctrl+C para detener)")

    try:
        while True:
            started = time.monotonic()
            sim_clock += timedelta(seconds=CYCLE_SECONDS)
            try:
                config = api.get_config(as_device=True)  # Consulta del dispositivo cada ciclo.
                if config is None:
                    log("Sin configuración en la API; esperando el setup…")
                elif model is None:
                    capacity = float(config["capacity_l"])
                    start = args.start_liters
                    if start is None:
                        start = api.latest_liters()
                    if start is None:
                        start = capacity * 0.7
                    model = WaterModel(capacity=capacity, level=min(start, capacity), rng=rng)
                    version = config["version"]
                    threshold_l = change_threshold_l(
                        float(config["diameter_m"]), args.threshold_mm, float(config["capacity_l"])
                    )
                    log(
                        f"Config v{version}: {capacity:.0f} L | umbral {threshold_l:.2f} L | "
                        f"nivel inicial {model.level:.1f} L"
                    )
                elif config["version"] != version:
                    model.rescale(float(config["capacity_l"]))
                    version = config["version"]
                    threshold_l = change_threshold_l(
                        float(config["diameter_m"]), args.threshold_mm, float(config["capacity_l"])
                    )
                    last_sent = None
                    log(
                        f"Config v{version} aplicada: {model.capacity:.0f} L | "
                        f"umbral {threshold_l:.2f} L"
                    )

                if model is not None:
                    model.step(sim_clock)
                    measured = model.measure(threshold_l)
                    if last_sent is None or abs(measured - last_sent) > threshold_l:
                        send = True
                    else:
                        # Forzar envío en los extremos (0 % y 100 %) aunque el cambio no supere
                        # el umbral de envío (AGENTS.md, sección 4.2), solo si difiere del último.
                        cap = model.capacity
                        send = (measured <= 0.0 or measured >= cap) and (
                            last_sent is None or measured != last_sent
                        )
                    if send:
                        reading_id = api.post_reading(measured)  # Sin timestamp: hora del servidor.
                        last_sent = round(measured, 2)
                        state = " (bomba)" if model.pumping else ""
                        log(f"POST liters={last_sent} -> 201 id={reading_id}{state}")
                if backoff:
                    log("Conexión recuperada")
                backoff = 0.0
            except NetworkError as error:
                backoff = min(60.0, max(2.0, backoff * 2))
                log(f"API no disponible ({error}); reintento en {backoff:.0f} s")
                time.sleep(backoff)
                continue
            time.sleep(max(0.0, interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        log("Generador detenido")
    finally:
        api.close()
    return 0


# ---------------------------------------------------------------------- CLI


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generador de datos ficticios del ESP32.")
    parser.add_argument(
        "--api",
        default=os.environ.get("GENERATOR_API_URL", "http://localhost:8001"),
        help="URL base de la API (o variable GENERATOR_API_URL). Por defecto :8001 (agua_sim).",
    )
    parser.add_argument("--seed", type=int, default=2026, help="Semilla (repetible).")
    parser.add_argument(
        "--threshold-mm",
        type=float,
        default=DEFAULT_THRESHOLD_MM,
        help="Umbral de envío en mm de agua (igual que CHANGE_THRESHOLD_MM del firmware).",
    )
    modes = parser.add_subparsers(dest="mode", required=True)

    history = modes.add_parser("historial", help="Genera días pasados de lecturas.")
    history.add_argument("--days", type=float, default=12, help="Días hacia atrás (12).")
    history.add_argument("--until", default=None, help="Fin del historial, ISO 8601 (ahora).")
    history.add_argument(
        "--start-percent", type=float, default=85, help="Nivel inicial en %% (85)."
    )
    history.add_argument(
        "--end-liters", type=float, default=None, help="Nivel al que debe terminar (opcional)."
    )
    history.add_argument(
        "--steer-hours", type=float, default=2, help="Horas para llegar a --end-liters (2)."
    )

    live = modes.add_parser("vivo", help="Envía datos en tiempo real como el dispositivo.")
    live.add_argument("--speed", type=float, default=1.0, help="Aceleración del modelo (1).")
    live.add_argument(
        "--start-liters", type=float, default=None, help="Nivel inicial (último registrado)."
    )

    args = parser.parse_args(argv)
    if args.mode == "historial" and args.days <= 0:
        parser.error("--days debe ser mayor que 0")
    if args.mode == "vivo" and args.speed <= 0:
        parser.error("--speed debe ser mayor que 0")
    if args.threshold_mm <= 0:
        parser.error("--threshold-mm debe ser mayor que 0")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    return run_history(args) if args.mode == "historial" else run_live(args)


if __name__ == "__main__":
    raise SystemExit(main())
