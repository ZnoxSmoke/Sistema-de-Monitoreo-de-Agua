# Cálculos del nivel de agua (AGENTS.md, secciones 4.2 y 5).
#
# Módulo PURO: no importa `machine`, `network` ni `ntptime`, así que funciona igual en
# MicroPython (ESP32) y en CPython (pruebas en la PC). El contenedor es un cilindro vertical.

import math

# Constantes acordadas (no cambiar sin confirmarlo; ver AGENTS.md, sección 12).
SPEED_OF_SOUND_M_S = 343.0  # Velocidad del sonido fija (20 °C), sin compensación.
MIN_DISTANCE_M = 0.02  # Zona ciega del HC-SR04.
MAX_DISTANCE_M = 4.0  # Alcance máximo útil del HC-SR04.
MIN_THRESHOLD_L = 0.1  # Umbral mínimo de envío para tinacos.
THRESHOLD_FLOOR_RATIO = 0.001  # En recipientes pequeños el mínimo es el 0.1 % de la capacidad.

CONFIG_KEYS = ("capacity_l", "diameter_m", "height_m", "version")


def echo_to_distance_m(echo_us):
    """Convierte la duración del eco (µs, ida y vuelta) a distancia en metros."""
    return echo_us * SPEED_OF_SOUND_M_S / 2 / 1e6


def is_valid_distance(distance_m):
    return MIN_DISTANCE_M <= distance_m <= MAX_DISTANCE_M


def cross_section_m2(diameter_m):
    radius = diameter_m / 2
    return math.pi * radius * radius


def total_volume_l(diameter_m, height_m):
    """Volumen geométrico del cilindro en litros."""
    return cross_section_m2(diameter_m) * height_m * 1000


def clamp(value, low, high):
    return max(low, min(high, value))


def water_height_m(distance_m, height_m, offset_m):
    """altura_agua = altura − (distancia − offset), acotada a [0, altura]."""
    return clamp(height_m - (distance_m - offset_m), 0.0, height_m)


def liters_remaining(distance_m, config, offset_m):
    """Litros restantes a partir de la distancia sensor-agua, acotados a [0, capacidad]."""
    height = water_height_m(distance_m, config["height_m"], offset_m)
    liters = cross_section_m2(config["diameter_m"]) * height * 1000
    return clamp(liters, 0.0, config["capacity_l"])


def percentage(liters, capacity_l):
    if capacity_l <= 0:
        return 0.0
    return clamp(liters / capacity_l * 100, 0.0, 100.0)


def threshold_floor_l(capacity_l):
    """Mínimo del umbral: min(0.1 L, 0.1 % de la capacidad).

    En tinacos (≥ 450 L) siempre es 0.1 L; solo baja en recipientes del banco de pruebas.
    """
    return min(MIN_THRESHOLD_L, capacity_l * THRESHOLD_FLOOR_RATIO)


def change_threshold_l(diameter_m, threshold_mm, capacity_l):
    """Umbral de envío: max(mínimo, área · mm de altura de agua).

    área_m² · (mm / 1000) m · 1000 L/m³ = área_m² · mm.
    """
    return max(threshold_floor_l(capacity_l), cross_section_m2(diameter_m) * threshold_mm)


def should_send(liters, last_sent, threshold_l):
    """Se envía si no hay valor registrado o si el cambio supera el umbral."""
    return last_sent is None or abs(liters - last_sent) > threshold_l


def at_limit(liters, capacity_l):
    """Devuelve True si la lectura está en un extremo que debe forzarse: vacío (0 %) o lleno (100 %).

    Se usa para enviar aunque el cambio no supere el umbral de envío (AGENTS.md, sección 4.2).
    """
    return liters <= 0.0 or liters >= capacity_l


def parse_config(data):
    """Valida la config recibida de la API (o leída de flash).

    Devuelve un dict con solo los campos que usa el firmware, o None si no es válida.
    """
    if not isinstance(data, dict):
        return None
    try:
        config = {
            "capacity_l": float(data["capacity_l"]),
            "diameter_m": float(data["diameter_m"]),
            "height_m": float(data["height_m"]),
            "version": int(data["version"]),
        }
    except (KeyError, TypeError, ValueError):
        return None
    if config["capacity_l"] <= 0 or config["diameter_m"] <= 0 or config["height_m"] <= 0:
        return None
    return config
