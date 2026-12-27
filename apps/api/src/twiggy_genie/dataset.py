"""Read-only validation of the supplied restaurant and dish seed files."""

import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


RESTAURANT_FIELDS = (
    "id", "name", "city", "cuisine", "description", "lat", "lng", "rating",
    "open_hours", "is_open", "price_band",
)
DISH_FIELDS = (
    "id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
    "allergens", "price", "prep_minutes", "rating",
)
ALLOWED_VEG_TYPES = {"veg", "egg", "nonveg"}
ALLOWED_ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}


class DatasetValidationError(ValueError):
    """Raised when supplied seed data is malformed or inconsistent."""


@dataclass(frozen=True)
class DatasetBundle:
    restaurants: list[dict[str, Any]]
    dishes: list[dict[str, Any]]


def parse_csv_value(value: str | None, reference: Any, field: str) -> Any:
    if value is None:
        raise DatasetValidationError(f"{field}: missing CSV value")
    if field == "allergens":
        return [] if value == "" else value.split(";")
    if isinstance(reference, bool):
        lowered = value.lower()
        if lowered not in {"true", "false"}:
            raise DatasetValidationError(f"{field}: expected true or false, got {value!r}")
        return lowered == "true"
    if isinstance(reference, int):
        try:
            return int(value)
        except ValueError as exc:
            raise DatasetValidationError(f"{field}: expected integer, got {value!r}") from exc
    if isinstance(reference, float):
        try:
            parsed = float(value)
        except ValueError as exc:
            raise DatasetValidationError(f"{field}: expected number, got {value!r}") from exc
        if not math.isfinite(parsed):
            raise DatasetValidationError(f"{field}: expected finite number")
        return parsed
    return value


def _read_json(path: Path) -> list[dict[str, Any]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DatasetValidationError(f"could not read {path.name}: {exc}") from exc
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise DatasetValidationError(f"{path.name}: expected a JSON array of objects")
    return value


def _read_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames is None:
                raise DatasetValidationError(f"{path.name}: missing CSV header")
            return list(reader)
    except OSError as exc:
        raise DatasetValidationError(f"could not read {path.name}: {exc}") from exc


def _check_fields(rows: list[dict[str, Any]], fields: tuple[str, ...], label: str) -> None:
    for index, row in enumerate(rows):
        if set(row) != set(fields):
            missing = sorted(set(fields) - set(row))
            extra = sorted(set(row) - set(fields))
            raise DatasetValidationError(f"{label}[{index}] fields differ; missing={missing}, extra={extra}")
        if any(value is None for value in row.values()):
            raise DatasetValidationError(f"{label}[{index}] contains a null value")


def _check_unique_ids(rows: list[dict[str, Any]], label: str) -> None:
    seen: set[str] = set()
    for row in rows:
        identifier = row.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise DatasetValidationError(f"{label} contains a missing/non-string ID")
        if identifier in seen:
            raise DatasetValidationError(f"{label} contains duplicate ID {identifier}")
        seen.add(identifier)


def validate_records(restaurants: list[dict[str, Any]], dishes: list[dict[str, Any]]) -> None:
    _check_fields(restaurants, RESTAURANT_FIELDS, "restaurants")
    _check_fields(dishes, DISH_FIELDS, "dishes")
    _check_unique_ids(restaurants, "restaurants")
    _check_unique_ids(dishes, "dishes")
    restaurant_ids = {row["id"] for row in restaurants}

    for row in restaurants:
        if not isinstance(row["is_open"], bool):
            raise DatasetValidationError(f"restaurant {row['id']}: is_open must be boolean")
        if not isinstance(row["price_band"], int) or isinstance(row["price_band"], bool):
            raise DatasetValidationError(f"restaurant {row['id']}: price_band must be integer")
        if not 1 <= row["price_band"] <= 4:
            raise DatasetValidationError(f"restaurant {row['id']}: price_band must be in [1, 4]")
        for field in ("lat", "lng", "rating"):
            if not isinstance(row[field], (int, float)) or isinstance(row[field], bool) or not math.isfinite(row[field]):
                raise DatasetValidationError(f"restaurant {row['id']}: {field} must be finite numeric")
        if not -90 <= row["lat"] <= 90 or not -180 <= row["lng"] <= 180:
            raise DatasetValidationError(f"restaurant {row['id']}: coordinates are outside valid ranges")
        if not 0 <= row["rating"] <= 5:
            raise DatasetValidationError(f"restaurant {row['id']}: rating must be in [0, 5]")

    for row in dishes:
        if row["restaurant_id"] not in restaurant_ids:
            raise DatasetValidationError(f"dish {row['id']}: unknown restaurant {row['restaurant_id']}")
        if row["veg_type"] not in ALLOWED_VEG_TYPES:
            raise DatasetValidationError(f"dish {row['id']}: invalid veg_type {row['veg_type']!r}")
        if not isinstance(row["jain_friendly"], bool):
            raise DatasetValidationError(f"dish {row['id']}: jain_friendly must be boolean")
        if not isinstance(row["allergens"], list) or any(tag not in ALLOWED_ALLERGENS for tag in row["allergens"]):
            raise DatasetValidationError(f"dish {row['id']}: invalid allergens")
        for field in ("spice_level", "price", "prep_minutes"):
            if not isinstance(row[field], int) or isinstance(row[field], bool):
                raise DatasetValidationError(f"dish {row['id']}: {field} must be integer")
        if not 0 <= row["spice_level"] <= 5:
            raise DatasetValidationError(f"dish {row['id']}: spice_level must be in [0, 5]")
        if row["price"] < 0 or row["prep_minutes"] <= 0:
            raise DatasetValidationError(f"dish {row['id']}: price/prep_minutes are out of range")
        if not isinstance(row["rating"], (int, float)) or isinstance(row["rating"], bool) or not math.isfinite(row["rating"]):
            raise DatasetValidationError(f"dish {row['id']}: rating must be finite numeric")
        if not 0 <= row["rating"] <= 5:
            raise DatasetValidationError(f"dish {row['id']}: rating must be in [0, 5]")


def _compare_csv(json_rows: list[dict[str, Any]], csv_rows: list[dict[str, str]], fields: tuple[str, ...], label: str) -> None:
    if len(json_rows) != len(csv_rows):
        raise DatasetValidationError(f"{label}: JSON has {len(json_rows)} rows, CSV has {len(csv_rows)}")
    if csv_rows and tuple(csv_rows[0].keys()) != fields:
        raise DatasetValidationError(f"{label}: CSV fields/order do not match required fields")
    by_id = {row["id"]: row for row in json_rows}
    csv_by_id: dict[str, dict[str, Any]] = {}
    for csv_row in csv_rows:
        identifier = csv_row.get("id", "")
        reference = by_id.get(identifier)
        if reference is None:
            raise DatasetValidationError(f"{label}: CSV has unknown ID {identifier!r}")
        if identifier in csv_by_id:
            raise DatasetValidationError(f"{label}: CSV has duplicate ID {identifier}")
        parsed = {field: parse_csv_value(csv_row[field], reference[field], field) for field in fields}
        if parsed != reference:
            differences = [field for field in fields if parsed[field] != reference[field]]
            raise DatasetValidationError(f"{label} {identifier}: JSON/CSV mismatch in {differences}")
        csv_by_id[identifier] = parsed


def load_dataset(dataset_dir: Path) -> DatasetBundle:
    restaurants = _read_json(dataset_dir / "restaurants.json")
    dishes = _read_json(dataset_dir / "dishes.json")
    restaurant_csv = _read_csv(dataset_dir / "restaurants.csv")
    dish_csv = _read_csv(dataset_dir / "dishes.csv")

    _check_fields(restaurants, RESTAURANT_FIELDS, "restaurants")
    _check_fields(dishes, DISH_FIELDS, "dishes")
    _compare_csv(restaurants, restaurant_csv, RESTAURANT_FIELDS, "restaurants")
    _compare_csv(dishes, dish_csv, DISH_FIELDS, "dishes")
    validate_records(restaurants, dishes)
    return DatasetBundle(restaurants=restaurants, dishes=dishes)
