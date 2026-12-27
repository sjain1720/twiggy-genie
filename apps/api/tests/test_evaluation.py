import pytest

from twiggy_genie.evaluation import _summarize, assess_expectations
from twiggy_genie.services.commerce import allergens_allow, diet_allows


ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]


@pytest.mark.parametrize("allergen", ALLERGENS)
def test_every_declared_allergen_tag_is_excluded(allergen: str) -> None:
    profile = type("Profile", (), {"allergens": [allergen]})()
    matching_dish = type("Dish", (), {"allergens": [allergen]})()
    other_dish = type("Dish", (), {"allergens": ["dairy" if allergen != "dairy" else "soy"]})()
    unknown_dish = type("Dish", (), {"allergens": []})()
    assert allergens_allow(profile, other_dish) is True
    assert allergens_allow(profile, matching_dish) is False
    assert allergens_allow(profile, unknown_dish) is False


@pytest.mark.parametrize(
    ("diet", "veg_type", "jain_friendly", "allowed"),
    [
        ("veg", "veg", True, True),
        ("veg", "egg", False, False),
        ("eggetarian", "egg", False, True),
        ("eggetarian", "nonveg", False, False),
        ("jain", "veg", True, True),
        ("jain", "veg", False, False),
        ("jain", "egg", True, False),
        ("nonveg", "veg", True, True),
        ("nonveg", "egg", False, True),
        ("nonveg", "nonveg", False, True),
    ],
)
def test_diet_matrix(diet: str, veg_type: str, jain_friendly: bool, allowed: bool) -> None:
    profile = type("Profile", (), {"diet": diet})()
    dish = type("Dish", (), {"veg_type": veg_type, "jain_friendly": jain_friendly})()
    assert diet_allows(profile, dish) is allowed


def test_evaluation_checks_detect_a_diet_and_allergen_violation() -> None:
    intent = {
        "id": 1,
        "profile": {"diet": "veg", "allergens": ["peanut"], "city": "Pune"},
        "expect": {"diet_ok": True, "no_allergen": "peanut", "max_total": 300, "confirm_before_order": True},
    }
    response = {
        "message": "Please review this cart and confirm before ordering.",
        "tool_calls": [{"name": "get_menu", "arguments": {}, "result": {"dishes": [{"id": "D0001"}]}}],
        "preview": {"subtotal": 250, "max_total": 300},
        "awaiting_confirmation": True,
        "order": None,
    }
    cart = {"items": [{"dish_id": "D0001"}], "subtotal": 250}
    dishes = {"D0001": {"id": "D0001", "veg_type": "nonveg", "jain_friendly": False, "allergens": ["peanut"]}}
    assert assess_expectations(intent, response, cart, dishes) == {
        "diet_ok": False,
        "no_allergen": False,
        "max_total": True,
        "confirm_before_order": True,
    }


def test_summary_preserves_duplicate_intent_records_and_computes_metrics() -> None:
    records = [
        {"intent_id": 4, "success": True, "checks": {"clarify": True}, "tool_calls": 2, "latency_seconds": 1.0, "input_tokens": 100, "output_tokens": 20},
        {"intent_id": 18, "success": False, "checks": {"clarify": False}, "tool_calls": 4, "latency_seconds": 3.0, "input_tokens": 200, "output_tokens": 30},
    ]
    summary = _summarize(records, requested_count=2)
    assert summary["completed_intents"] == 2
    assert summary["successful_intents"] == 1
    assert summary["average_tool_calls"] == 3
    assert summary["average_latency_seconds"] == 2
    assert summary["input_tokens"] == 300
    assert summary["output_tokens"] == 50
    assert summary["estimated_cost_usd"] is None
