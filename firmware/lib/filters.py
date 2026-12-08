# Filtros de ruido para las mediciones del HC-SR04 (AGENTS.md, sección 4.2).
#
# Módulo PURO: funciona en MicroPython y en CPython.

# Umbral de rechazo de picos: se descarta cualquier eco que se desvíe más de
# SPIKE_REJECT_PCT de la mediana preliminar (porcentaje, no valor fijo).
# El HC-SR04 a veces devuelve rebotes (ej. 2.8 m cuando el agua está a 0.5 m);
# esta función los elimina antes de calcular la mediana definitiva.
#
# Usar un porcentaje hace el filtro adaptativo: en recipientes pequeños el
# umbral absoluto es menor, en tinacos grandes es mayor, siempre proporcional
# al nivel medido.
SPIKE_REJECT_PCT = 0.05  # 5 % de la mediana preliminar


def median(values):
    """Mediana de una lista no vacía de números."""
    if not values:
        raise ValueError("median() requiere al menos un valor")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def reject_spikes(values, max_deviation_pct=SPIKE_REJECT_PCT):
    """Descarta mediciones del HC-SR04 que se desvíen más de `max_deviation_pct`
    (fracción, ej. 0.05 = 5 %) de la mediana preliminar.

    Devuelve la lista de valores válidos, o `None` si no queda ninguno tras el
    filtrado (en cuyo caso el ciclo no envía nada).
    """
    if not values:
        return None
    preliminary = median(values)
    # Umbral absoluto derivado del porcentaje de la mediana. Si la mediana es 0
    # (contenedor vacío), se usa un umbral mínimo absoluto para evitar rechazar
    # todo por división por cero.
    max_deviation_m = preliminary * max_deviation_pct if preliminary > 0 else 0.001
    valid = [v for v in values if abs(v - preliminary) <= max_deviation_m]
    if not valid:
        return None
    return valid


class Ema:
    """Media móvil exponencial: valor = α · nuevo + (1 − α) · anterior."""

    def __init__(self, alpha):
        if not 0 < alpha <= 1:
            raise ValueError("alpha debe estar en (0, 1]")
        self.alpha = alpha
        self.value = None

    def update(self, sample):
        if self.value is None:
            self.value = sample
        else:
            self.value = self.alpha * sample + (1 - self.alpha) * self.value
        return self.value

    def reset(self):
        self.value = None
