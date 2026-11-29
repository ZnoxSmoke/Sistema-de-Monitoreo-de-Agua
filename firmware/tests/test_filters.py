import os
import sys

# En el ESP32 los módulos de lib/ se importan directamente (lib está en sys.path).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))

import unittest

from filters import Ema, median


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
