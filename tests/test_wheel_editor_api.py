import base64
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

import start_site
from category_database import ensure_category_fields, load_category_data


class WheelEditorApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.wheels_directory = self.root / "Wheels"
        self.database_directory = self.root / "database"
        self.wheels_directory.mkdir()
        self.database_directory.mkdir()
        shutil.copy2(
            PROJECT_ROOT / "database" / "wheelsData.ods",
            self.database_directory / "wheelsData.ods",
        )
        ensure_category_fields(
            "wheels",
            [("description", "Description"), ("image_file", "Image file")],
            self.database_directory,
        )
        self.patches = [
            patch.object(start_site, "wheel_directory", self.wheels_directory),
            patch.object(start_site, "database_directory", self.database_directory),
        ]
        for patcher in self.patches:
            patcher.start()
        self.addCleanup(self.temporary_directory.cleanup)
        self.addCleanup(lambda: [patcher.stop() for patcher in self.patches])
        self.handler = start_site.SetupRequestHandler.__new__(start_site.SetupRequestHandler)

    def payload(self):
        return {
            "id": "wheel-api-test",
            "values": {
                "id": "wheel-api-test",
                "marque": "Test",
                "modele": "API",
                "diametre_mm": 72,
                "largeur_mm": 60,
                "duro_a": 80,
                "roll_speed": 5,
                "grip": 6,
                "freinage": 5,
                "durabilite": 7,
                "downhill": 5.75,
                "freeride": 6,
                "vitesse_de_pointe": 7,
                "offset_mm": -2,
                "core_diameter_mm": 44,
                "core_width_mm": 40,
                "average_price": 75.5,
                "description": "Description initiale",
                "image_file": "",
            },
            "imageDataUrl": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xfftest-image").decode("ascii"),
        }

    def test_api_creates_wheel_and_image_then_updates_same_row(self):
        payload = self.payload()
        created = self.handler._save_wheel(payload)
        image_name = created["values"]["image_file"]
        self.assertTrue((self.wheels_directory / image_name).is_file())
        self.assertEqual((self.wheels_directory / image_name).read_bytes(), b"\xff\xd8\xfftest-image")

        payload["values"]["description"] = "Description modifiée"
        payload["values"]["image_file"] = image_name
        payload["imageDataUrl"] = None
        updated = self.handler._save_wheel(payload)

        self.assertEqual(updated["values"]["description"], "Description modifiée")
        self.assertEqual(updated["values"]["image_file"], image_name)
        self.assertEqual(updated["values"]["average_price"], 75.5)
        data = load_category_data("wheels", self.database_directory)
        self.assertEqual(sum(item["id"] == payload["id"] for item in data["items"]), 1)

    def test_api_rejects_invalid_wheel_without_creating_a_row(self):
        payload = self.payload()
        payload["values"]["diametre_mm"] = 0
        with self.assertRaisesRegex(ValueError, "diametre_mm"):
            self.handler._save_wheel(payload)
        data = load_category_data("wheels", self.database_directory)
        self.assertFalse(any(item["id"] == payload["id"] for item in data["items"]))


if __name__ == "__main__":
    unittest.main()
