# Hora confiable vía NTP (solo MicroPython). El RTC del ESP32 queda en UTC.

import time

import ntptime

SYNC_EVERY_MS = 6 * 3600 * 1000  # Resincronizar cada 6 h.
RETRY_MS = 60 * 1000  # Reintentar cada minuto si NTP falla.
MIN_VALID_YEAR = 2025  # Una fecha anterior indica que el RTC no está sincronizado.


class Clock:
    def __init__(self, host, timeout_s=2):
        ntptime.host = host
        ntptime.timeout = timeout_s
        self.synced = False
        self._next_sync = None  # ticks_ms del próximo intento

    def maybe_sync(self):
        """Sincroniza con NTP si toca. Requiere red; nunca lanza excepciones."""
        now = time.ticks_ms()
        if self._next_sync is not None and time.ticks_diff(self._next_sync, now) > 0:
            return
        try:
            ntptime.settime()
            self.synced = time.gmtime()[0] >= MIN_VALID_YEAR
            self._next_sync = time.ticks_add(now, SYNC_EVERY_MS if self.synced else RETRY_MS)
            print("[ntp] hora UTC:", self.iso_utc())
        except (OSError, OverflowError, IndexError) as error:
            self._next_sync = time.ticks_add(now, RETRY_MS)
            print("[ntp] sin sincronizar:", error)

    def iso_utc(self):
        """Hora actual en ISO 8601 UTC, o None si no hay hora confiable."""
        if not self.synced:
            return None
        t = time.gmtime()
        if t[0] < MIN_VALID_YEAR:
            return None
        return "{:04d}-{:02d}-{:02d}T{:02d}:{:02d}:{:02d}Z".format(*t[:6])
