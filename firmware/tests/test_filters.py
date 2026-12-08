import os
import sys

# En el ESP32 los módulos de lib/ se importan directamente (lib está en sys.path).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))

import unittest

from filters import Ema, median, reject_spikes


class MedianTests(unittest.TestCase):
    def test_odd_and_even(self):
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_rejects_outliers(self):
        # Un eco falso (rebote) no mueve la mediana.
        self.assertEqual(median([0.50, 0.51, 0.50, 2.80, 0.49, 0.50, 0.51]), 0.50)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            median([])


class RejectSpikesTests(unittest.TestCase):
    def test_removes_outlier(self):
        # Un eco falso (2.80 m) se descarta; la mediana de los válidos queda.
        # Mediana = 0.50 m, umbral = 5 % · 0.50 = 0.025 m; 2.80 se desvía 2.30 m.
        result = reject_spikes([0.50, 0.51, 0.50, 2.80, 0.49, 0.50, 0.51])
        self.assertIsNotNone(result)
        self.assertLess(len(result), 7)
        self.assertNotIn(2.80, result)

    def test_keeps_all_when_no_spikes(self):
        values = [0.50, 0.51, 0.50, 0.49, 0.50, 0.51, 0.50]
        result = reject_spikes(values)
        self.assertEqual(len(result), 7)

    def test_rejects_outlier_proportional_to_large_median(self):
        # Mediana grande (2.0 m), umbral = 5 % · 2.0 = 0.10 m.
        # Un eco a 2.20 m se desvía 0.20 m > 0.10 m: se rechaza.
        result = reject_spikes([2.00, 2.01, 2.00, 2.20, 1.99, 2.00, 2.01])
        self.assertIsNotNone(result)
        self.assertNotIn(2.20, result)

    def test_keeps_close_values_when_median_is_large(self):
        # Mediana grande (2.0 m), umbral = 0.10 m. Un eco a 2.08 m se desvía 0.08 m ≤ 0.10 m: se conserva.
        result = reject_spikes([2.00, 2.01, 2.00, 2.08, 1.99, 2.00, 2.01])
        self.assertEqual(len(result), 7)

    def test_empty_returns_none(self):
        self.assertIsNone(reject_spikes([]))

    def test_zero_median_uses_minimum_absolute_threshold(self):
        # Mediana = 0 m; se usa umbral absoluto mínimo (1 mm) para no rechazar todo.
        # Un eco a 0.0005 m (0.5 mm) está dentro del umbral: se conserva.
        result = reject_spikes([0.00, 0.00, 0.00, 0.0005, 0.00, 0.00, 0.00])
        self.assertIsNotNone(result)
        self.assertIn(0.0005, result)

    def test_zero_median_rejects_large_spike(self):
        # Mediana = 0 m; umbral mínimo 1 mm. Un eco a 0.01 m (1 cm) se rechaza.
        result = reject_spikes([0.00, 0.00, 0.00, 0.01, 0.00, 0.00, 0.00])
        self.assertIsNotNone(result)
        self.assertNotIn(0.01, result)

    def test_custom_percentage(self):
        # Con 1 % de umbral, un eco a 0.55 m sobre mediana 0.50 m (desvío 0.05 m = 10 %) se rechaza.
        result = reject_spikes([0.50, 0.51, 0.50, 0.55, 0.49, 0.50, 0.51], max_deviation_pct=0.01)
        self.assertIsNotNone(result)
        self.assertNotIn(0.55, result)


class EmaTests(unittest.TestCase):
    def test_first_value_and_smoothing(self):
        ema = Ema(0.3)
        self.assertEqual(ema.update(100.0), 100.0)
        self.assertAlmostEqual(ema.update(110.0), 103.0)  # 0.3·110 + 0.7·100
        self.assertAlmostEqual(ema.update(110.0), 105.1)

    def test_reduces_noise(self):
        ema = Ema(0.3)
        noisy = [500 + (3 if i % 2 else -3) for i in range(40)]  # ±3 L alternando
        for sample in noisy:
            value = ema.update(sample)
        self.assertLess(abs(value - 500), 1.0)

    def test_follows_real_change(self):
        ema = Ema(0.3)
        ema.update(500.0)
        for _ in range(15):  # 15 ciclos de 10 s = 2.5 min
            value = ema.update(400.0)
        self.assertLess(abs(value - 400), 1.0)

    def test_reset(self):
        ema = Ema(0.3)
        ema.update(100.0)
        ema.reset()
        self.assertEqual(ema.update(50.0), 50.0)

    def test_invalid_alpha(self):
        for alpha in (0, -0.1, 1.5):
            with self.subTest(alpha=alpha), self.assertRaises(ValueError):
                Ema(alpha)


if __name__ == "__main__":
    unittest.main()
