"""Validate or import dataset rows without deleting existing database data."""

import argparse
import os
from pathlib import Path

from sqlalchemy.orm import Session

from twiggy_genie.database import make_session_factory
from twiggy_genie.dataset import DatasetBundle, load_dataset
from twiggy_genie.models import Dish, Restaurant


class DatasetConflictError(ValueError):
    """An existing source ID has values that differ from the supplied dataset."""


def _insert_or_check(session: Session, model: type[Restaurant] | type[Dish], rows: list[dict], label: str) -> int:
    inserted = 0
    for row in rows:
        existing = session.get(model, row["id"])
        if existing is None:
            session.add(model(**row))
            inserted += 1
            continue
        differences = [key for key, value in row.items() if getattr(existing, key) != value]
        if differences:
            raise DatasetConflictError(
                f"existing {label} {row['id']} differs from source fields: {', '.join(differences)}"
            )
    session.flush()
    return inserted


def seed_dataset(session: Session, bundle: DatasetBundle) -> tuple[int, int]:
    """Insert missing source rows; keep matching rows and reject conflicts.

    The operation is transactional and never deletes or overwrites an existing row.
    """
    with session.begin():
        restaurants_inserted = _insert_or_check(session, Restaurant, bundle.restaurants, "restaurant")
        dishes_inserted = _insert_or_check(session, Dish, bundle.dishes, "dish")
    return restaurants_inserted, dishes_inserted


def main() -> int:
    project_root = Path(__file__).resolve().parents[4]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=project_root / "dataset")
    parser.add_argument("--validate-only", action="store_true", help="validate files without connecting to PostgreSQL")
    arguments = parser.parse_args()

    try:
        bundle = load_dataset(arguments.dataset_dir)
        print(f"Validated {len(bundle.restaurants)} restaurants and {len(bundle.dishes)} dishes.")
        if arguments.validate_only:
            return 0
        if not os.environ.get("DATABASE_URL"):
            raise RuntimeError("DATABASE_URL is required unless --validate-only is used")
        factory = make_session_factory()
        with factory() as session:
            restaurant_count, dish_count = seed_dataset(session, bundle)
        print(f"Inserted {restaurant_count} restaurants and {dish_count} dishes; existing matching rows were preserved.")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"seed error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
