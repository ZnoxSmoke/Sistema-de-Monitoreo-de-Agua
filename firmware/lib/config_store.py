# Caché de la configuración del contenedor en la flash del ESP32 (`config.json`).
#
# Permite seguir midiendo tras un reinicio aunque la API no esté disponible.
# Usa solo `json` y archivos, así que también funciona en CPython.

import json

import calc

DEFAULT_PATH = "config.json"


def load(path=DEFAULT_PATH):
    """Config guardada y válida, o None."""
    try:
        with open(path) as f:
            return calc.parse_config(json.load(f))
    except (OSError, ValueError):
        return None


def save(config, path=DEFAULT_PATH):
    """Guarda la config; devuelve False si no se pudo escribir."""
    try:
        with open(path, "w") as f:
            json.dump(config, f)
        return True
    except OSError:
        return False
