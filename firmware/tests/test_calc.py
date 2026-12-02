import os
import sys

# En el ESP32 los módulos de lib/ se importan directamente (lib está en sys.path).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))

import math
import unittest

import calc

# Contenedor ficticio: Ø 1.1 m, h 1.05 m (≈ 997.8 L geométricos), capacidad 1000 L.
CONFIG = {"capacity_l": 1000.0, "diameter_m": 1.1, "height_m": 1.05, "version": 1}
OFFSET = 0.05
AREA = math.pi * 0.55**2


class DistanceTests(unittest.TestCase):
    def test_echo_to_distance_uses_343_m_s(self):
        # 5831 µs de ida y vuelta a 343 m/s ≈ 1.000 m.
        self.assertAlmostEqual(calc.echo_to_distance_m(5831), 1.0, places=3)
        self.assertEqual(calc.SPEED_OF_SOUND_M_S, 343.0)

    def test_valid_range_2cm_to_4m(self):
        self.assertTrue(calc.is_valid_distance(0.02))
        self.assertTrue(calc.is_valid_distance(4.0))
        self.assertFalse(calc.is_valid_distance(0.019))
        self.assertFalse(calc.is_valid_distance(4.01))


class LitersTests(unittest.TestCase):
    def test_full_tank_when_distance_equals_offset(self):
        liters = calc.liters_remaining(OFFSET, CONFIG, OFFSET)
        self.assertAlmostEqual(liters, AREA * 1.05 * 1000, places=3)

    def test_empty_tank(self):
        self.assertEqual(calc.liters_remaining(OFFSET + 1.05, CONFIG, OFFSET), 0.0)

    def test_half_tank(self):
        liters = calc.liters_remaining(OFFSET + 0.525, CONFIG, OFFSET)
        self.assertAlmostEqual(liters, AREA * 0.525 * 1000, places=3)

    def test_formula_matches_agents_md(self):
        # altura_agua = altura − (distancia − offset)
        distance = 0.40
        expected_height = 1.05 - (distance - OFFSET)
        self.assertAlmostEqual(calc.water_height_m(distance, 1.05, OFFSET), expected_height)
        self.assertAlmostEqual(
            calc.liters_remaining(distance, CONFIG, OFFSET), AREA * expected_height * 1000
        )

    def test_distance_below_offset_is_clamped_to_full(self):
        # Ruido con el tanque lleno: el agua no puede superar la altura del contenedor.
        self.assertAlmostEqual(calc.water_height_m(0.03, 1.05, OFFSET), 1.05)

    def test_distance_beyond_bottom_is_clamped_to_zero(self):
        self.assertEqual(calc.water_height_m(3.0, 1.05, OFFSET), 0.0)

    def test_liters_clamped_to_capacity(self):
        small = dict(CONFIG, capacity_l=900.0)  # Capacidad declarada menor que la geométrica.
        self.assertEqual(calc.liters_remaining(OFFSET, small, OFFSET), 900.0)

    def test_percentage_clamped(self):
        self.assertEqual(calc.percentage(500, 1000), 50.0)
        self.assertEqual(calc.percentage(1200, 1000), 100.0)
        self.assertEqual(calc.percentage(-5, 1000), 0.0)
        self.assertEqual(calc.percentage(10, 0), 0.0)

    def test_total_volume(self):
        self.assertAlmostEqual(calc.total_volume_l(1.1, 1.05), 997.8, places=1)


class ThresholdTests(unittest.TestCase):
    def test_threshold_from_water_height(self):
        # área · mm: Ø 1.1 m con 2 mm ≈ 1.90 L
        self.assertAlmostEqual(calc.change_threshold_l(1.1, 2.0, 1000), AREA * 2.0, places=6)
        self.assertAlmostEqual(calc.change_threshold_l(1.1, 2.0, 1000), 1.90, places=2)
        self.assertAlmostEqual(calc.change_threshold_l(0.9, 2.0, 600), 1.27, places=2)
        self.assertAlmostEqual(calc.change_threshold_l(1.55, 2.0, 2500), 3.77, places=2)

    def test_real_tanks_keep_minimum_of_0_1_l(self):
        # En todo el rango real (450–2500 L) el mínimo es 0.1 L, como antes.
        for capacity in (450, 1000, 2500):
            with self.subTest(capacity=capacity):
                self.assertEqual(calc.threshold_floor_l(capacity), calc.MIN_THRESHOLD_L)
        self.assertEqual(calc.change_threshold_l(0.1, 0.1, 450), calc.MIN_THRESHOLD_L)

    def test_bench_containers_use_2_mm_of_water(self):
        # Banco de pruebas: mínimo = 0.1 % de la capacidad, domina el término de 2 mm.
        self.assertAlmostEqual(calc.threshold_floor_l(6), 0.006)
        self.assertAlmostEqual(calc.threshold_floor_l(0.5), 0.0005)
        area_20cm = math.pi * 0.10**2
        self.assertAlmostEqual(calc.change_threshold_l(0.20, 2.0, 6), area_20cm * 2.0)  # ≈ 0.063 L
        self.assertAlmostEqual(calc.change_threshold_l(0.20, 2.0, 6), 0.063, places=3)
        self.assertAlmostEqual(calc.change_threshold_l(0.08, 2.0, 0.5), 0.010, places=3)

    def test_bench_liters_for_small_container(self):
        # Recipiente de 6 L: Ø 0.20 m, h 0.19 m, sensor a 3 cm del nivel máximo.
        small = {"capacity_l": 6.0, "diameter_m": 0.20, "height_m": 0.19, "version": 1}
        area = math.pi * 0.10**2
        self.assertAlmostEqual(calc.liters_remaining(0.03, small, 0.03), 5.969, places=3)
        self.assertAlmostEqual(calc.liters_remaining(0.125, small, 0.03), area * 0.095 * 1000)
        self.assertEqual(calc.liters_remaining(0.25, small, 0.03), 0.0)

    def test_should_send(self):
        self.assertTrue(calc.should_send(500.0, None, 1.9))  # Primer valor
        self.assertFalse(calc.should_send(501.8, 500.0, 1.9))  # Por debajo del umbral: no
        self.assertTrue(calc.should_send(501.95, 500.0, 1.9))
        self.assertTrue(calc.should_send(498.0, 500.0, 1.9))  # También al bajar


class LimitTests(unittest.TestCase):
    """Pruebas de at_limit(): forzar envío en 0 % y 100 % aunque no supere el umbral."""

    def test_full_tank_is_at_limit(self):
        self.assertTrue(calc.at_limit(1000.0, 1000.0))

    def test_above_capacity_is_at_limit(self):
        # liters_remaining ya clampea, pero at_limit también lo cubre por si acaso.
        self.assertTrue(calc.at_limit(1001.0, 1000.0))

    def test_below_full_is_not_at_limit(self):
        self.assertFalse(calc.at_limit(999.9, 1000.0))

    def test_empty_tank_is_at_limit(self):
        self.assertTrue(calc.at_limit(0.0, 1000.0))

    def test_above_empty_is_not_at_limit(self):
        self.assertFalse(calc.at_limit(0.01, 1000.0))

    def test_small_container_full_is_at_limit(self):
        self.assertTrue(calc.at_limit(6.0, 6.0))

    def test_small_container_empty_is_at_limit(self):
        self.assertTrue(calc.at_limit(0.0, 0.5))


class ParseConfigTests(unittest.TestCase):
    API_RESPONSE = {
        "capacity_l": 1000.0,
        "diameter_m": 1.1,
        "height_m": 1.05,
        "raw_retention_days": 3,
        "history_retention_weeks": 2,
        "version": 4,
        "updated_at": "2026-01-10T12:00:00Z",
    }

    def test_keeps_only_used_fields(self):
        self.assertEqual(
            calc.parse_config(self.API_RESPONSE),
            {"capacity_l": 1000.0, "diameter_m": 1.1, "height_m": 1.05, "version": 4},
        )

    def test_accepts_integers(self):
        config = calc.parse_config(dict(self.API_RESPONSE, capacity_l=1000, height_m=1))
        self.assertEqual(config["capacity_l"], 1000.0)

    def test_rejects_invalid(self):
        for bad in (
            None,
            [],
            {},
            dict(self.API_RESPONSE, diameter_m=0),
            dict(self.API_RESPONSE, height_m=-1),
            dict(self.API_RESPONSE, capacity_l="mucho"),
            {k: v for k, v in self.API_RESPONSE.items() if k != "version"},
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(calc.parse_config(bad))


if __name__ == "__main__":
    unittest.main()
