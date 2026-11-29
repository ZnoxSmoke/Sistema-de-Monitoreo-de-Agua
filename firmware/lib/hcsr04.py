# Driver del sensor ultrasónico HC-SR04 (solo MicroPython).
#
# TRIG: pulso de 10 µs. ECHO: pulso en alto cuya duración es el tiempo de ida y vuelta.
# ECHO entrega 5 V: usar divisor de voltaje hacia el GPIO del ESP32 (AGENTS.md, sección 8).

import time

import calc
from machine import Pin, time_pulse_us

# 30 ms de espera máxima del eco ≈ 5 m de distancia (más que el alcance útil de 4 m).
ECHO_TIMEOUT_US = 30000


class HCSR04:
    def __init__(self, trig_pin, echo_pin):
        self._trig = Pin(trig_pin, Pin.OUT, value=0)
        self._echo = Pin(echo_pin, Pin.IN)

    def ping_us(self):
        """Dispara una medición y devuelve la duración del eco en µs (negativo si falla)."""
        self._trig.value(0)
        time.sleep_us(5)
        self._trig.value(1)
        time.sleep_us(10)
        self._trig.value(0)
        # time_pulse_us devuelve -2 si el eco no empieza y -1 si no termina a tiempo.
        return time_pulse_us(self._echo, 1, ECHO_TIMEOUT_US)

    def sample_distances_m(self, samples, interval_ms):
        """Toma `samples` mediciones y devuelve solo las distancias válidas (metros)."""
        distances = []
        for i in range(samples):
            if i:
                time.sleep_ms(interval_ms)  # La hoja de datos pide ≥ 60 ms entre disparos.
            echo_us = self.ping_us()
            if echo_us > 0:
                distance = calc.echo_to_distance_m(echo_us)
                if calc.is_valid_distance(distance):
                    distances.append(distance)
        return distances
