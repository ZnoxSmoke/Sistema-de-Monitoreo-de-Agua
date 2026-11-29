import os
import sys

# En el ESP32 los módulos de lib/ se importan directamente (lib está en sys.path).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))

import json
import os
import tempfile
import unittest

import config_store

CONFIG = {"capacity_l": 1000.0, "diameter_m": 1.1, "height_m": 1.05, "version": 2}


class ConfigStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "config.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_and_load(self):
        self.assertTrue(config_store.save(CONFIG, self.path))
        self.assertEqual(config_store.load(self.path), CONFIG)

    def test_missing_file(self):
        self.assertIsNone(config_store.load(self.path))

    def test_corrupt_or_invalid_file(self):
        with open(self.path, "w") as f:
            f.write("{no es json")
        self.assertIsNone(config_store.load(self.path))
        with open(self.path, "w") as f:
            json.dump(dict(CONFIG, diameter_m=0), f)
        self.assertIsNone(config_store.load(self.path))


if __name__ == "__main__":
    unittest.main()
