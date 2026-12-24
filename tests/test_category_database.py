import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))

from category_database import (
    CATEGORIES,
    _OFFICE_NS,
    _TABLE_NS,
    _row_values,
    ensure_category_fields,
    load_category_data,
    save_category_item,
)


class CategoryDatabaseTests(unittest.TestCase):
    def test_all_category_workbooks_have_an_id_column(self):
        for category in CATEGORIES:
            with self.subTest(category=category["slug"]):
                data = load_category_data(category["slug"], PROJECT_ROOT / "database")
                self.assertIn("id", {field["key"] for field in data["fields"]})
                workbook_path = PROJECT_ROOT / "database" / category["workbook"]
                with ZipFile(workbook_path) as workbook:
                    content = ElementTree.fromstring(workbook.read("content.xml"))
                sheet = content.find(
                    f"{{{_OFFICE_NS}}}body/{{{_OFFICE_NS}}}spreadsheet/{{{_TABLE_NS}}}table"
                )
                rows = sheet.findall(f"{{{_TABLE_NS}}}table-row")
                row_values = [_row_values(row) for row in rows]
                self.assertEqual(row_values[0].get(0), "Paramètres généraux")
                self.assertEqual(row_values[1].get(0), "Paramètres avancés")
                if data["items"]:
                    self.assertEqual(row_values[2].get(1), data["items"][0]["id"])

    def test_wheel_fields_are_typed_and_values_are_read(self):
        data = load_category_data("wheels", PROJECT_ROOT / "database")
        wheel = next(item for item in data["items"] if item["id"] == "b08de291-1d40-45b7-a29a-f748561cc006")
        fields = {field["key"]: field for field in data["fields"]}

        self.assertEqual(fields["diametre_mm"]["type"], "number")
        self.assertEqual(fields["diametre_mm"]["group"], "general")
        self.assertEqual(fields["lip_profile"]["group"], "advanced")
        self.assertEqual(data["groups"]["general"], "Paramètres généraux")
        self.assertEqual(data["groups"]["advanced"], "Paramètres avancés")
        self.assertEqual(wheel["values"]["diametre_mm"], 82)

    def test_truck_ids_and_values_remain_aligned_with_fields(self):
        data = load_category_data("trucks", PROJECT_ROOT / "database")
        truck = next(item for item in data["items"] if item["id"] == "truck-precision-180")

        self.assertEqual(truck["values"]["nom"], "Trucks Precision 180")
        self.assertEqual(truck["values"]["marque_modele"], "Precision 180")
        self.assertEqual(truck["values"]["stability"], "Élevée")
        self.assertEqual(truck["values"]["height"], "Bas")
        self.assertEqual(truck["values"]["angle"], 45)

    def test_board_workbook_loads_fields_from_two_header_rows(self):
        data = load_category_data("board", PROJECT_ROOT / "database")

        self.assertEqual(
            {item["id"] for item in data["items"]},
            {"board-drop-38", "board-topmount-36"},
        )
        self.assertEqual(
            data["groups"],
            {
                "general": "Paramètres généraux",
                "advanced": "Paramètres avancés",
            },
        )
        groups = {field["key"]: field["group"] for field in data["fields"]}
        for key in (
            "id", "nom", "marque_modele", "longueur_in",
            "construction", "concave", "flex", "montage",
        ):
            self.assertEqual(groups.get(key), "general", key)
        self.assertLessEqual(set(groups.values()), {"general", "advanced"})

    def test_empty_category_workbook_returns_no_products(self):
        data = load_category_data("semelles", PROJECT_ROOT / "database")

        self.assertEqual(data["items"], [])
        self.assertEqual({field["key"] for field in data["fields"]}, {"id", "nom"})
        self.assertEqual({field["group"] for field in data["fields"]}, {"general"})

    def test_legacy_single_header_row_remains_supported(self):
        content = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
 xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
 <office:body><office:spreadsheet><table:table>
  <table:table-row>
   <table:table-cell office:value-type="string"><text:p>ID</text:p></table:table-cell>
   <table:table-cell office:value-type="string"><text:p>Diamètre (mm)</text:p></table:table-cell>
  </table:table-row>
  <table:table-row>
   <table:table-cell office:value-type="string"><text:p>wheel-legacy</text:p></table:table-cell>
   <table:table-cell office:value-type="float" office:value="72"/>
  </table:table-row>
 </table:table></office:spreadsheet></office:body>
</office:document-content>"""
        content = content.encode("utf-8")
        with tempfile.TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "wheelsData.ods"
            with ZipFile(workbook_path, "w", ZIP_DEFLATED) as workbook:
                workbook.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
                workbook.writestr("content.xml", content)

            data = load_category_data("wheels", temporary_directory)

        self.assertEqual(data["items"][0]["id"], "wheel-legacy")
        self.assertEqual(data["items"][0]["values"]["diametre_mm"], 72)
        self.assertTrue(all(field["group"] == "general" for field in data["fields"]))

    def test_unknown_category_is_rejected(self):
        with self.assertRaises(KeyError):
            load_category_data("unknown", PROJECT_ROOT / "database")

    def test_wheel_rows_can_be_created_and_updated_with_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "wheelsData.ods"
            shutil.copy2(PROJECT_ROOT / "database" / "wheelsData.ods", workbook_path)
            ensure_category_fields(
                "wheels",
                [("description", "Description"), ("image_file", "Image file")],
                temporary_directory,
            )
            original = load_category_data("wheels", temporary_directory)["items"][0]
            save_category_item(
                "wheels",
                original["id"],
                {"description": "Description éditée", "image_file": "ma-roue.jpg"},
                temporary_directory,
            )
            created_id = "wheel-test-001"
            save_category_item(
                "wheels",
                created_id,
                {
                    "id": created_id,
                    "marque": "Test",
                    "modele": "Modèle",
                    "diametre_mm": 72,
                    "description": "Nouvelle roue",
                    "image_file": "test.jpg",
                },
                temporary_directory,
            )

            data = load_category_data("wheels", temporary_directory)
            updated = next(item for item in data["items"] if item["id"] == original["id"])
            created = next(item for item in data["items"] if item["id"] == created_id)
            self.assertEqual(updated["values"]["description"], "Description éditée")
            self.assertEqual(updated["values"]["image_file"], "ma-roue.jpg")
            self.assertEqual(updated["values"]["marque"], original["values"]["marque"])
            self.assertEqual(created["values"]["modele"], "Modèle")
            self.assertEqual(created["values"]["diametre_mm"], 72)

    def test_wheel_row_write_rejects_unknown_fields_without_changing_workbook(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "wheelsData.ods"
            shutil.copy2(PROJECT_ROOT / "database" / "wheelsData.ods", workbook_path)
            ensure_category_fields(
                "wheels",
                [("description", "Description"), ("image_file", "Image file")],
                temporary_directory,
            )
            original_bytes = workbook_path.read_bytes()
            with self.assertRaisesRegex(ValueError, "Champ\\(s\\) inconnu"):
                save_category_item(
                    "wheels",
                    "wheel-test-002",
                    {"unknown_parameter": "value"},
                    temporary_directory,
                )
            self.assertEqual(workbook_path.read_bytes(), original_bytes)


if __name__ == "__main__":
    unittest.main()
