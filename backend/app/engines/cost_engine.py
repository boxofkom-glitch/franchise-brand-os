"""Deterministic cost engine.

RULE (see project brief section 30): food cost is a business-critical
calculation. It is ALWAYS computed here, in plain Python, never by an LLM.
An AI layer may *suggest* a recipe or a price; this module is the only
authority on whether it is financially valid.

food_cost_ratio = recipe_cost / selling_price_excluding_tax

FOOD_COST_MAX = 0.30   -> above this, the recipe is REJECTED, full stop.
FOOD_COST_TARGET = 0.27 -> the ratio we actually aim for.
"""

from dataclasses import dataclass, field
from enum import Enum

from app.config import get_settings

settings = get_settings()

FOOD_COST_MAX = settings.food_cost_max
FOOD_COST_TARGET = settings.food_cost_target


class FoodCostStatus(str, Enum):
    OK = "OK"  # at or below target
    WARN = "WARN"  # above target but at/below max
    REJECT = "REJECT"  # above max — must not be approved


@dataclass
class RecipeIngredientLine:
    ingredient_id: str
    name: str
    quantity: float  # in `unit`
    unit: str
    unit_price: float | None  # price per 1 `unit`, None if PRICE_MISSING
    price_status: str = "ACTIVE"  # ACTIVE | PRICE_MISSING | EXPIRED

    @property
    def line_cost(self) -> float:
        if self.unit_price is None:
            return 0.0
        return round(self.quantity * self.unit_price, 4)


@dataclass
class FoodCostEvaluation:
    recipe_cost: float
    selling_price_excl_tax: float
    ratio: float
    status: FoodCostStatus
    missing_prices: list[str] = field(default_factory=list)
    suggestions: list[dict] = field(default_factory=list)


def compute_recipe_cost(lines: list[RecipeIngredientLine]) -> tuple[float, list[str]]:
    """Sums ingredient line costs. Returns (total_cost, missing_ingredient_names).

    Never silently invents a price: any line with unit_price=None is excluded
    from the sum and reported as missing so the caller can block/flag it.
    """
    total = 0.0
    missing: list[str] = []
    for line in lines:
        if line.unit_price is None or line.price_status == "PRICE_MISSING":
            missing.append(line.name)
            continue
        total += line.line_cost
    return round(total, 4), missing


def excl_tax_price(selling_price_incl_tax: float, tax_rate: float) -> float:
    """selling_price_incl_tax includes VAT; convert to excl-tax basis for costing."""
    if tax_rate < 0:
        raise ValueError("tax_rate cannot be negative")
    return round(selling_price_incl_tax / (1 + tax_rate), 4)


def evaluate_food_cost(
    lines: list[RecipeIngredientLine],
    selling_price_incl_tax: float,
    tax_rate: float = 0.10,
) -> FoodCostEvaluation:
    if selling_price_incl_tax <= 0:
        raise ValueError("selling_price_incl_tax must be > 0")

    recipe_cost, missing = compute_recipe_cost(lines)
    price_excl_tax = excl_tax_price(selling_price_incl_tax, tax_rate)
    ratio = round(recipe_cost / price_excl_tax, 4) if price_excl_tax else 1.0

    if ratio > FOOD_COST_MAX:
        status = FoodCostStatus.REJECT
    elif ratio > FOOD_COST_TARGET:
        status = FoodCostStatus.WARN
    else:
        status = FoodCostStatus.OK

    suggestions = []
    if status == FoodCostStatus.REJECT:
        suggestions = build_correction_suggestions(recipe_cost, price_excl_tax, tax_rate)

    return FoodCostEvaluation(
        recipe_cost=recipe_cost,
        selling_price_excl_tax=price_excl_tax,
        ratio=ratio,
        status=status,
        missing_prices=missing,
        suggestions=suggestions,
    )


def build_correction_suggestions(recipe_cost: float, price_excl_tax: float, tax_rate: float) -> list[dict]:
    """When a recipe is REJECTed, propose concrete, code-computed corrective
    levers. These are proposals for a human/AI to pick from — this function
    never applies a change itself. Order follows brief section 30:
    1) grammage, 2) component swap (out of scope here), 3) ingredient
    (out of scope here), 4) supplier (out of scope here), 5) selling price.
    """
    suggestions = []

    # Lever 1: reduce recipe cost (e.g. via grammage) to hit target ratio at current price
    target_cost = round(price_excl_tax * FOOD_COST_TARGET, 4)
    if target_cost < recipe_cost:
        reduction_pct = round((1 - target_cost / recipe_cost) * 100, 1)
        suggestions.append(
            {
                "lever": "reduce_recipe_cost",
                "description": f"Reduce recipe cost from {recipe_cost} to {target_cost} "
                f"(~{reduction_pct}% cut) via grammage or ingredient substitution to hit target.",
                "target_recipe_cost": target_cost,
            }
        )

    # Lever 5: raise selling price to hit target ratio at current recipe cost
    required_price_excl = round(recipe_cost / FOOD_COST_TARGET, 4)
    required_price_incl = round(required_price_excl * (1 + tax_rate), 2)
    suggestions.append(
        {
            "lever": "increase_selling_price",
            "description": f"Raise selling price (incl. tax) to at least {required_price_incl} "
            f"to hit the {int(FOOD_COST_TARGET * 100)}% target at current recipe cost.",
            "required_selling_price_incl_tax": required_price_incl,
        }
    )

    return suggestions


def aggregate_allergens(ingredient_allergens: list[list[str]]) -> list[str]:
    """Deterministic allergen aggregation — union of all ingredient allergen
    lists, never inferred or guessed by AI."""
    seen: set[str] = set()
    for allergen_list in ingredient_allergens:
        seen.update(allergen_list)
    return sorted(seen)
