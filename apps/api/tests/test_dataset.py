from pathlib import Path
import unittest

from twiggy_genie.dataset import (
    DatasetValidationError,
    load_dataset,
    parse_csv_value,
    validate_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class DatasetTests(unittest.TestCase):
    def test_supplied_dataset_validates(self) -> None:
        bundle = load_dataset(PROJECT_ROOT / "dataset")
        self.assertEqual(len(bundle.restaurants), 120)
        self.assertEqual(len(bundle.dishes), 3000)
        self.assertEqual(bundle.restaurants[0]["id"], "R001")
        self.assertEqual(bundle.dishes[0]["id"], "D0001")

    def test_empty_csv_allergens_are_empty_lists(self) -> None:
        self.assertEqual(parse_csv_value("", [], "allergens"), [])

    def test_allergen_tags_are_not_normalized(self) -> None:
        self.assertEqual(parse_csv_value("dairy;soy", [], "allergens"), ["dairy", "soy"])

    def test_invalid_boolean_is_rejected(self) -> None:
        with self.assertRaises(DatasetValidationError):
            parse_csv_value("yes", True, "is_open")

    def test_missing_csv_cell_is_rejected(self) -> None:
        with self.assertRaisesRegex(DatasetValidationError, "missing CSV value"):
            parse_csv_value(None, 10, "price")

    def test_duplicate_ids_are_rejected(self) -> None:
        restaurant = {
            "id": "R001", "name": "One", "city": "Pune", "cuisine": "Test",
            "description": "Data", "lat": 18.0, "lng": 73.0, "rating": 4.0,
            "open_hours": "", "is_open": True, "price_band": 1,
        }
        with self.assertRaisesRegex(DatasetValidationError, "duplicate ID R001"):
            validate_records([restaurant, dict(restaurant)], [])

    def test_dangling_dish_restaurant_is_rejected(self) -> None:
        dish = {
            "id": "D0001", "restaurant_id": "R404", "name": "Test", "veg_type": "veg",
            "jain_friendly": True, "spice_level": 0, "allergens": [], "price": 100,
            "prep_minutes": 10, "rating": 4.0,
        }
        with self.assertRaisesRegex(DatasetValidationError, "unknown restaurant R404"):
            validate_records([], [dish])


if __name__ == "__main__":
    unittest.main()
