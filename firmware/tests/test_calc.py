import os
import sys

# En el ESP32 los módulos de lib/ se importan directamente (lib está en sys.path).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))

import math
import unittest

import calc

# Contenedor ficticio: Ø 0.2 m, h 0.19 m (≈ 5.97 L geométricos), capacidad 1.5 L.
CONFIG = {"capacity_l": 1.5, "diameter_m": 0.2, "height_m": 0.19, "version": 1}
OFFSET = 0.03
AREA = math.pi * 0.10**2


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
        # distancia = offset → tanque lleno → litros = capacidad (clampeado).
        liters = calc.liters_remaining(OFFSET, CONFIG, OFFSET)
        self.assertEqual(liters, CONFIG["capacity_l"])

    def test_empty_tank(self):
        self.assertEqual(calc.liters_remaining(OFFSET + 0.19, CONFIG, OFFSET), 0.0)

    def test_half_tank(self):
        # altura_agua = 0.095 m → litros geométricos ≈ 2.98 L, clampéados a 1.5 L.
        liters = calc.liters_remaining(OFFSET + 0.095, CONFIG, OFFSET)
        self.assertEqual(liters, CONFIG["capacity_l"])

    def test_formula_matches_agents_md(self):
        # altura_agua = altura − (distancia − offset). Usamos distancia pequeña
        # para que el resultado no se clampée a la capacidad.
        distance = OFFSET + 0.01  # 1 cm por debajo del nivel máximo
        expected_height = 0.19 - (distance - OFFSET)
        self.assertAlmostEqual(calc.water_height_m(distance, 0.19, OFFSET), expected_height)
        geometric = AREA * expected_height * 1000
        self.assertAlmostEqual(
            calc.liters_remaining(distance, CONFIG, OFFSET),
            min(geometric, CONFIG["capacity_l"]),
        )

    def test_distance_below_offset_is_clamped_to_full(self):
        # Ruido con el tanque lleno: el agua no puede superar la altura del contenedor.
        self.assertAlmostEqual(calc.water_height_m(0.01, 0.19, OFFSET), 0.19)

    def test_distance_beyond_bottom_is_clamped_to_zero(self):
        self.assertEqual(calc.water_height_m(1.0, 0.19, OFFSET), 0.0)

    def test_liters_clamped_to_capacity(self):
        small = dict(CONFIG, capacity_l=1.0)  # Capacidad declarada menor que la geométrica.
        self.assertEqual(calc.liters_remaining(OFFSET, small, OFFSET), 1.0)

    def test_percentage_clamped(self):
        self.assertEqual(calc.percentage(0.75, 1.5), 50.0)
        self.assertEqual(calc.percentage(2.0, 1.5), 100.0)
        self.assertEqual(calc.percentage(-5, 1.5), 0.0)
        self.assertEqual(calc.percentage(10, 0), 0.0)

    def test_total_volume(self):
        self.assertAlmostEqual(calc.total_volume_l(0.2, 0.19), 5.969, places=1)


class ThresholdTests(unittest.TestCase):
    def test_threshold_from_water_height(self):
        # área · mm: Ø 0.2 m con 2 mm ≈ 0.063 L
        self.assertAlmostEqual(calc.change_threshold_l(0.2, 2.0, 1.5), AREA * 2.0, places=6)
        self.assertAlmostEqual(calc.change_threshold_l(0.2, 2.0, 1.5), 0.063, places=3)
        self.assertAlmostEqual(calc.change_threshold_l(0.08, 2.0, 2.0), 0.010, places=3)

    def test_small_containers_use_percentage_floor(self):
        # En recipientes pequeños (0.1–2 L), el mínimo es 0.1 % de la capacidad.
        self.assertAlmostEqual(calc.threshold_floor_l(2.0), 0.002)
        self.assertAlmostEqual(calc.threshold_floor_l(0.1), 0.0001)
        # Con Ø 0.1 m y 2 mm, área·mm = 0.000785 > floor 0.0001, domina el área.
        result = calc.change_threshold_l(0.1, 2.0, 0.1)
        self.assertGreater(result, calc.threshold_floor_l(0.1))

    def test_small_liters_for_container(self):
        # Recipiente de 1.5 L: Ø 0.20 m, h 0.19 m, sensor a 3 cm del nivel máximo.
        small = {"capacity_l": 1.5, "diameter_m": 0.20, "height_m": 0.19, "version": 1}
        # distancia = offset → tanque lleno → clampéo a capacidad.
        self.assertEqual(calc.liters_remaining(0.03, small, 0.03), small["capacity_l"])
        # 12.5 cm por debajo del offset: altura_agua ≈ 0.065 m → ≈ 2.04 L, clampéo a 1.5.
        self.assertEqual(calc.liters_remaining(0.125, small, 0.03), small["capacity_l"])
        # 25 cm por debajo del offset: altura_agua = 0 → 0 L.
        self.assertEqual(calc.liters_remaining(0.25, small, 0.03), 0.0)

    def test_should_send(self):
        self.assertTrue(calc.should_send(1.0, None, 0.063))  # Primer valor
        self.assertFalse(calc.should_send(1.05, 1.0, 0.063))  # Por debajo del umbral: no
        self.assertTrue(calc.should_send(1.07, 1.0, 0.063))
        self.assertTrue(calc.should_send(0.93, 1.0, 0.063))  # También al bajar


class LimitTests(unittest.TestCase):
    """Pruebas de at_limit(): forzar envío en 0 % y 100 % aunque no supere el umbral."""

    def test_full_tank_is_at_limit(self):
        self.assertTrue(calc.at_limit(1.5, 1.5))

    def test_above_capacity_is_at_limit(self):
        # liters_remaining ya clampea, pero at_limit también lo cubre por si acaso.
        self.assertTrue(calc.at_limit(1.6, 1.5))

    def test_below_full_is_not_at_limit(self):
        self.assertFalse(calc.at_limit(1.49, 1.5))

    def test_empty_tank_is_at_limit(self):
        self.assertTrue(calc.at_limit(0.0, 1.5))

    def test_above_empty_is_not_at_limit(self):
        self.assertFalse(calc.at_limit(0.01, 1.5))

    def test_small_container_full_is_at_limit(self):
        self.assertTrue(calc.at_limit(2.0, 2.0))

    def test_small_container_empty_is_at_limit(self):
        self.assertTrue(calc.at_limit(0.0, 0.1))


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
