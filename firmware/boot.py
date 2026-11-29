# Arranque mínimo: se ejecuta antes de main.py. Sin lógica de la aplicación.

import gc

import esp

esp.osdebug(None)  # Silencia los mensajes de depuración del sistema en el puerto serie.
gc.collect()
