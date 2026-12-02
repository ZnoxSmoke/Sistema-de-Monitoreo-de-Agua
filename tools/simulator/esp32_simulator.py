#!/usr/bin/env python3
"""Simulador del ESP32 (solo datos ficticios).

Se comporta ante la API exactamente como lo hará el hardware real (AGENTS.md, sección 8):

- Cada ciclo de 10 s consulta `GET /api/config`; si cambió `version`, recalcula.
- Genera un nivel ficticio en litros (0 ≤ litros ≤ capacidad).
- Solo hace `POST /api/readings` con `{"liters": ...}` si la diferencia respecto al
  último valor registrado supera el umbral de envío del firmware (AGENTS.md, sección 4.2):
  `max(0.1 L, área_m² · mm)`, con 2 mm por defecto. `timestamp` es opcional (`--timestamp`).
- Si falla la red, reintenta con espera acotada sin detener su ciclo de medición.
- No envía el header `X-Client` (ese header solo lo envía el frontend).

No depende del backend ni del frontend: solo usa la biblioteca estándar de Python.

Ejemplo:
    python esp32_simulator.py --api http://localhost:8000 --scenario consumo_normal --speed 10
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, datetime

CYCLE_SECONDS = 10.0  # Intervalo de medición del ESP32 (no cambiar sin acuerdo).
MIN_THRESHOLD_L = 0.1  # Umbral mínimo de envío (igual que el firmware; no cambiar sin acuerdo).
DEFAULT_THRESHOLD_MM = 2.0  # mm de altura de agua (igual que CHANGE_THRESHOLD_MM del firmware).
HTTP_TIMEOUT_S = 5.0
MAX_BACKOFF_S = 60.0
# URL a la que se apunta durante el escenario `api_caida` (puerto sin servicio).
UNREACHABLE_API = "http://127.0.0.1:9"

SCENARIOS = {
    "consumo_normal": "Consumo con eventos aleatorios de uso y rellenado al bajar del 20 %.",
    "llenado": "Llenado continuo desde el 10 % hasta la capacidad.",
    "estable": "Nivel estable con ruido < 0.1 L: solo consultas de config, sin lecturas.",
    "cambio_config": "Consumo normal; a mitad de ejecución el 'usuario' cambia la config.",
    "desconexion": "Consumo normal; después deja de consultar la API un rato y vuelve.",
    "api_caida": "Consumo normal; durante unos ciclos la API no responde (reintentos).",
    "limites": "Vacía hasta 0 L, se mantiene, llena hasta la capacidad y se mantiene.",
    "duplicados": "Envía cada lectura dos veces con el mismo timestamp (retransmisión).",
    "sin_timestamp": "Consumo normal enviando solo `liters` (sin timestamp).",
}


def change_threshold_l(diameter_m: float, threshold_mm: float, capacity_l: float) -> float:
    """Misma regla que `firmware/lib/calc.py`: max(min(0.1 L, 0.1 % cap.), área_m² · mm)."""
    floor = min(MIN_THRESHOLD_L, capacity_l * 0.001)
    return max(floor, math.pi * (diameter_m / 2) ** 2 * threshold_mm)


def log(message: str) -> None:
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


class NetworkError(Exception):
    """La API no respondió (sin red, caída o tiempo de espera agotado)."""


def http_json(method: str, url: str, body: dict | None = None, headers: dict | None = None):
    """Petición HTTP mínima. Devuelve `(status, json | None)`."""
    data = json.dumps(body, separators=(",", ":")).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            return error.code, json.loads(raw) if raw else None
        except ValueError:
            return error.code, None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
        raise NetworkError(str(error)) from error


@dataclass
class Device:
    api: str
    scenario: str
    send_timestamp: bool
    rng: random.Random
    threshold_mm: float = DEFAULT_THRESHOLD_MM
    threshold_l: float = MIN_THRESHOLD_L
    config: dict | None = None
    version: int | None = None
    true_level: float = 0.0  # Nivel "real" ficticio del agua, en litros.
    last_sent: float | None = None  # Último valor registrado con éxito en la API.
    cycle: int = 0
    backoff_s: float = 0.0
    retry_at: float = 0.0
    state: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- red
    def base_url(self) -> str:
        if self.scenario == "api_caida" and 30 <= self.cycle < 45:
            return UNREACHABLE_API
        return self.api

    def network_allowed(self) -> bool:
        return time.monotonic() >= self.retry_at

    def network_failed(self, error: Exception) -> None:
        self.backoff_s = min(MAX_BACKOFF_S, max(2.0, self.backoff_s * 2))
        self.retry_at = time.monotonic() + self.backoff_s
        log(f"Red no disponible ({error}); reintento en {self.backoff_s:.0f} s")

    def network_ok(self) -> None:
        if self.backoff_s:
            log("Conexión recuperada")
        self.backoff_s = 0.0
        self.retry_at = 0.0

    def poll_config(self) -> None:
        status, body = http_json("GET", f"{self.base_url()}/api/config")
        self.network_ok()
        if status == 404:
            if self.config is None:
                log("Sin configuración en la API; esperando a que se haga el setup…")
            return
        if status != 200 or not isinstance(body, dict):
            log(f"Respuesta inesperada de /api/config: {status}")
            return
        if body.get("version") != self.version:
            self.apply_config(body)

    def apply_config(self, new: dict) -> None:
        capacity = float(new["capacity_l"])
        if self.config is None:
            self.true_level = capacity * self.initial_fraction()
        else:
            # El ESP32 recalcula con las nuevas características: conservamos la fracción.
            fraction = self.true_level / float(self.config["capacity_l"])
            self.true_level = capacity * fraction
            # El último valor registrado ya no es comparable con la nueva geometría.
            self.last_sent = None
        self.threshold_l = change_threshold_l(float(new["diameter_m"]), self.threshold_mm, capacity)
        log(
            f"Config v{new.get('version')} aplicada: {capacity:g} L, "
            f"Ø {new['diameter_m']} m, h {new['height_m']} m | umbral {self.threshold_l:.3f} L"
        )
        self.config = new
        self.version = new.get("version")

    def post_reading(self, liters: float) -> bool:
        payload: dict = {"liters": round(liters, 2)}
        if self.send_timestamp or self.scenario == "duplicados":
            payload["timestamp"] = datetime.now(UTC).isoformat(timespec="seconds")
        sends = 2 if self.scenario == "duplicados" else 1
        for attempt in range(sends):
            status, body = http_json("POST", f"{self.base_url()}/api/readings", payload)
            self.network_ok()
            if status != 201:
                log(f"Lectura rechazada ({status}): {body}")
                return False
            suffix = " (duplicado)" if attempt else ""
            log(f"POST {payload} -> 201 id={body.get('id') if body else '?'}{suffix}")
        return True

    # ---------------------------------------------------------- medición
    @property
    def capacity(self) -> float:
        return float(self.config["capacity_l"]) if self.config else 0.0

    def initial_fraction(self) -> float:
        return {"llenado": 0.10, "limites": 0.30}.get(self.scenario, 0.70)

    def advance_level(self) -> None:
        """Evoluciona el nivel ficticio durante un ciclo de 10 s simulados."""
        cap = self.capacity
        level = self.true_level
        if self.scenario == "estable":
            pass
        elif self.scenario == "llenado":
            level += 0.4 * CYCLE_SECONDS
        elif self.scenario == "limites":
            phase = self.state.setdefault("phase", "vaciar")
            hold = self.state.get("hold", 0)
            if phase == "vaciar":
                level -= 3.0 * CYCLE_SECONDS
                if level <= 0:
                    self.state.update(phase="mantener_vacio", hold=12)
            elif phase == "mantener_vacio":
                self.state["hold"] = hold - 1
                if hold <= 0:
                    self.state["phase"] = "llenar"
            elif phase == "llenar":
                level += 3.0 * CYCLE_SECONDS
                if level >= cap:
                    self.state["phase"] = "mantener_lleno"
        else:
            level = self.consumption_step(level, cap)
        self.true_level = min(max(level, 0.0), cap)

    def consumption_step(self, level: float, cap: float) -> float:
        refilling = self.state.get("refilling", False)
        if refilling or level < 0.20 * cap:
            self.state["refilling"] = level < 0.95 * cap
            return level + 0.5 * CYCLE_SECONDS
        remaining = self.state.get("use_cycles", 0)
        if remaining <= 0 and self.rng.random() < 0.15:
            remaining = self.rng.randint(1, 30)
            self.state["rate"] = self.rng.uniform(0.05, 0.4)  # L/s
        if remaining > 0:
            self.state["use_cycles"] = remaining - 1
            return level - self.state["rate"] * CYCLE_SECONDS
        return level

    def measure(self) -> float:
        """Litros 'medidos': nivel ficticio + ruido pequeño (< umbral), acotado."""
        # ±0.04 L en tinacos; en recipientes pequeños, menos de la mitad del umbral para que
        # dos mediciones ruidosas nunca lo superen (escenario `estable` sin envíos).
        amplitude = min(0.04, self.threshold_l * 0.4)
        noise = self.rng.uniform(-amplitude, amplitude)
        return min(max(self.true_level + noise, 0.0), self.capacity)

    # ------------------------------------------------------------- ciclo
    def run_cycle(self) -> None:
        if not self.network_allowed():
            return  # En espera de reintento: el ciclo de medición sigue.
        try:
            self.poll_config()
            if self.config is None:
                return
            liters = self.measure()
            changed = self.last_sent is None or abs(liters - self.last_sent) > self.threshold_l
            if not changed:
                # Forzar envío en los extremos (0 % y 100 %) aunque el cambio no supere
                # el umbral de envío (AGENTS.md, sección 4.2), solo si difiere del último.
                cap = self.capacity
                at_limit = liters <= 0.0 or liters >= cap
                if not at_limit:
                    return
                if self.last_sent is not None and liters == self.last_sent:
                    return
            # Solo se actualiza el último valor registrado si la API lo aceptó.
            if self.post_reading(liters):
                self.last_sent = round(liters, 2)
        except NetworkError as error:
            self.network_failed(error)


def change_config_as_user(api: str, rng: random.Random) -> None:
    """Simula al usuario cambiando la config desde el setup (como lo haría el frontend)."""
    status, current = http_json("GET", f"{api}/api/config", headers={"X-Client": "web"})
    if status != 200 or not isinstance(current, dict):
        log("No se pudo leer la config para cambiarla")
        return
    new_capacity = rng.choice([c for c in (750, 1100, 1700, 2500) if c != current["capacity_l"]])
    payload = {
        "capacity_l": new_capacity,
        "diameter_m": current["diameter_m"],
        "height_m": current["height_m"],
        "raw_retention_days": current["raw_retention_days"],
        "history_retention_weeks": current["history_retention_weeks"],
    }
    status, _ = http_json("PUT", f"{api}/api/config", payload, headers={"X-Client": "web"})
    log(f"[usuario] PUT /api/config capacidad={new_capacity} L -> {status}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulador del ESP32 (solo datos ficticios).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Escenarios:\n" + "\n".join(f"  {k:15} {v}" for k, v in SCENARIOS.items()),
    )
    parser.add_argument(
        "--api",
        default=os.environ.get("SIMULATOR_API_URL", "http://localhost:8000"),
        help="URL base de la API (o variable SIMULATOR_API_URL).",
    )
    parser.add_argument("--scenario", choices=SCENARIOS, default="consumo_normal")
    parser.add_argument(
        "--speed", type=float, default=1.0, help="Aceleración del tiempo (10 = 1 s por ciclo)."
    )
    parser.add_argument("--cycles", type=int, default=0, help="Ciclos a ejecutar (0 = infinito).")
    parser.add_argument(
        "--timestamp", action="store_true", help="Enviar `timestamp` (dispositivo con hora NTP)."
    )
    parser.add_argument(
        "--offline-seconds",
        type=float,
        default=45.0,
        help="Segundos reales sin consultar la API en el escenario `desconexion`.",
    )
    parser.add_argument(
        "--threshold-mm",
        type=float,
        default=DEFAULT_THRESHOLD_MM,
        help="Umbral de envío en mm de agua (igual que CHANGE_THRESHOLD_MM del firmware).",
    )
    parser.add_argument("--seed", type=int, default=None, help="Semilla para repetir la serie.")
    args = parser.parse_args(argv)
    if args.speed <= 0:
        parser.error("--speed debe ser mayor que 0")
    if args.threshold_mm <= 0:
        parser.error("--threshold-mm debe ser mayor que 0")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    rng = random.Random(args.seed)
    device = Device(
        api=args.api.rstrip("/"),
        scenario=args.scenario,
        send_timestamp=args.timestamp and args.scenario != "sin_timestamp",
        threshold_mm=args.threshold_mm,
        rng=rng,
    )
    interval = CYCLE_SECONDS / args.speed
    log(f"Simulador ESP32 -> {device.api} | escenario={args.scenario} | ciclo={interval:.2f} s")

    try:
        while args.cycles == 0 or device.cycle < args.cycles:
            started = time.monotonic()
            if args.scenario == "cambio_config" and device.cycle == 20:
                try:
                    change_config_as_user(device.api, rng)
                except NetworkError as error:
                    log(f"[usuario] no se pudo cambiar la config: {error}")
            if args.scenario == "desconexion" and device.cycle == 15:
                log(f"Dispositivo sin comunicación durante {args.offline_seconds:.0f} s reales…")
                time.sleep(args.offline_seconds)
                log("Dispositivo de vuelta")
            device.advance_level()
            device.run_cycle()
            device.cycle += 1
            time.sleep(max(0.0, interval - (time.monotonic() - started)))
    except KeyboardInterrupt:
        log("Simulador detenido")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
