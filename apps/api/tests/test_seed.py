from pathlib import Path
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from twiggy_genie.dataset import DatasetBundle, load_dataset
from twiggy_genie.models import Base, Dish, Restaurant
from twiggy_genie.seed import DatasetConflictError, seed_dataset


class SeedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
        self.restaurant = {
            "id": "R001", "name": "One", "city": "Pune", "cuisine": "Test",
            "description": "Fixture", "lat": 18.0, "lng": 73.0, "rating": 4.0,
            "open_hours": "", "is_open": True, "price_band": 1,
        }
        self.dish = {
            "id": "D0001", "restaurant_id": "R001", "name": "Dish", "veg_type": "veg",
            "jain_friendly": True, "spice_level": 0, "allergens": [], "price": 100,
            "prep_minutes": 10, "rating": 4.0,
        }
        self.bundle = DatasetBundle([self.restaurant], [self.dish])

    def tearDown(self) -> None:
        self.session.close()
        self.engine.dispose()

    def test_seed_is_repeatable_without_updates_or_deletes(self) -> None:
        self.assertEqual(seed_dataset(self.session, self.bundle), (1, 1))
        self.assertEqual(seed_dataset(self.session, self.bundle), (0, 0))
        self.assertEqual(self.session.query(Restaurant).count(), 1)
        self.assertEqual(self.session.query(Dish).count(), 1)

    def test_conflicting_source_id_rolls_back_without_overwrite(self) -> None:
        seed_dataset(self.session, self.bundle)
        changed = dict(self.restaurant, name="Different")
        with self.assertRaises(DatasetConflictError):
            seed_dataset(self.session, DatasetBundle([changed], []))
        self.session.expire_all()
        self.assertEqual(self.session.get(Restaurant, "R001").name, "One")

    def test_full_supplied_dataset_imports_idempotently(self) -> None:
        project_root = Path(__file__).resolve().parents[3]
        bundle = load_dataset(project_root / "dataset")
        self.assertEqual(seed_dataset(self.session, bundle), (120, 3000))
        self.assertEqual(seed_dataset(self.session, bundle), (0, 0))


if __name__ == "__main__":
    unittest.main()
