# Filtros de ruido para las mediciones del HC-SR04 (AGENTS.md, sección 4.2).
#
# Módulo PURO: funciona en MicroPython y en CPython.


def median(values):
    """Mediana de una lista no vacía de números."""
    if not values:
        raise ValueError("median() requiere al menos un valor")
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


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
