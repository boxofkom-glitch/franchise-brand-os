import pytest

from app.engines.cost_engine import (
    FoodCostStatus,
    RecipeIngredientLine,
    aggregate_allergens,
    compute_recipe_cost,
    evaluate_food_cost,
    excl_tax_price,
)


def make_line(name, qty, unit_price, unit="g", price_status="ACTIVE"):
    return RecipeIngredientLine(
        ingredient_id=name, name=name, quantity=qty, unit=unit, unit_price=unit_price, price_status=price_status
    )


def test_excl_tax_price():
    assert excl_tax_price(11.0, 0.10) == pytest.approx(10.0, abs=0.01)


def test_compute_recipe_cost_sums_lines():
    lines = [make_line("rice", 150, 0.004), make_line("chicken", 120, 0.012)]
    cost, missing = compute_recipe_cost(lines)
    assert cost == pytest.approx(150 * 0.004 + 120 * 0.012, abs=1e-6)
    assert missing == []


def test_compute_recipe_cost_excludes_missing_price_and_reports_it():
    lines = [make_line("rice", 150, 0.004), make_line("mystery_sauce", 20, None, price_status="PRICE_MISSING")]
    cost, missing = compute_recipe_cost(lines)
    assert cost == pytest.approx(0.6, abs=1e-6)
    assert missing == ["mystery_sauce"]


def test_food_cost_ok_status_below_target():
    # recipe cost 2.00, price incl tax 11.00 (10% VAT) -> excl 10.00 -> ratio 0.20
    lines = [make_line("stuff", 1, 2.00, unit="portion")]
    result = evaluate_food_cost(lines, selling_price_incl_tax=11.0, tax_rate=0.10)
    assert result.status == FoodCostStatus.OK
    assert result.ratio == pytest.approx(0.20, abs=0.001)


def test_food_cost_warn_status_between_target_and_max():
    # cost 2.80, price excl 10.00 -> ratio 0.28 (between 0.27 target and 0.30 max)
    lines = [make_line("stuff", 1, 2.80, unit="portion")]
    result = evaluate_food_cost(lines, selling_price_incl_tax=11.0, tax_rate=0.10)
    assert result.status == FoodCostStatus.WARN


def test_food_cost_reject_status_above_max_and_never_silently_passes():
    # cost 4.00, price excl 10.00 -> ratio 0.40 > 0.30 max -> MUST reject
    lines = [make_line("stuff", 1, 4.00, unit="portion")]
    result = evaluate_food_cost(lines, selling_price_incl_tax=11.0, tax_rate=0.10)
    assert result.status == FoodCostStatus.REJECT
    assert result.ratio > 0.30
    # a rejected recipe must always come with corrective suggestions
    assert len(result.suggestions) >= 1
    levers = {s["lever"] for s in result.suggestions}
    assert "increase_selling_price" in levers


def test_food_cost_rejects_are_never_silently_approved_this_is_the_critical_gate():
    """This is the single most important test in the system per the product
    brief: a food_cost ratio above 30% must be impossible to treat as valid."""
    lines = [make_line("premium_wagyu", 200, 0.09, unit="g")]  # 18.00 cost
    result = evaluate_food_cost(lines, selling_price_incl_tax=11.0, tax_rate=0.10)  # price excl = 10.00
    assert result.ratio == pytest.approx(1.8, abs=0.01)
    assert result.status == FoodCostStatus.REJECT


def test_missing_price_is_flagged_not_invented():
    lines = [make_line("unpriced_item", 100, None, price_status="PRICE_MISSING")]
    result = evaluate_food_cost(lines, selling_price_incl_tax=11.0, tax_rate=0.10)
    assert "unpriced_item" in result.missing_prices
    # cost of an all-missing recipe is 0 -> would look artificially OK, so the
    # caller (recipe/menu QA) must independently check missing_prices before
    # ever approving. We assert the flag survives regardless of ratio.
    assert result.missing_prices == ["unpriced_item"]


def test_aggregate_allergens_is_union_not_guess():
    result = aggregate_allergens([["gluten", "soy"], ["egg"], ["soy"]])
    assert result == ["egg", "gluten", "soy"]


def test_zero_or_negative_selling_price_rejected_by_validation():
    lines = [make_line("stuff", 1, 1.0, unit="portion")]
    with pytest.raises(ValueError):
        evaluate_food_cost(lines, selling_price_incl_tax=0, tax_rate=0.10)
