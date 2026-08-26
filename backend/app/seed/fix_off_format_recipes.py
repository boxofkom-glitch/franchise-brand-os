"""One-off surgical correction: 2 of Urban Crousty's 6 bowls (Beef Urban,
Crispy Veggie) were built on noodle/salad bases, which is off-format for
the real French "riz crousty" concept (always rice + crispy protein +
sauce — see menu_engine.urban_crousty_menu_specs docstring). This script
rebuilds ONLY those 2 recipes from the corrected menu_engine specs, without
touching the other 4 already-correct bowls or re-running the whole
pipeline — avoids wasting the image-generation spend already committed on
the other items (brief section 45: propagate a source change to exactly
the dependents it affects, nothing more).

Usage: python -m app.seed.fix_off_format_recipes <project_id>
"""

import os
import sys

from app.database import SessionLocal
from app import models
from app.engines import menu_engine, recipe_engine
from app.engines.cost_engine import RecipeIngredientLine, evaluate_food_cost
from app.engines.project_engine import DEMO_PRICE_INCL_TAX_BY_CATEGORY, _get_or_create_ingredient

ITEMS_TO_FIX = {"Beef Urban", "Crispy Veggie"}


def run(project_id: str):
    db = SessionLocal()
    project = db.get(models.Project, project_id)
    if not project:
        print(f"No project with id {project_id}")
        return

    specs_by_name = {s.name: s for s in menu_engine.urban_crousty_menu_specs()}

    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id, models.MenuItem.name.in_(ITEMS_TO_FIX))
        .all()
    )

    for item in menu_items:
        spec = specs_by_name.get(item.name)
        if not spec:
            print(f"No corrected spec found for '{item.name}', skipping.")
            continue

        recipe = item.recipe
        old_lines_summary = ", ".join(f"{ri.ingredient.name}:{ri.quantity}{ri.unit}" for ri in recipe.ingredients)
        print(f"Fixing '{item.name}' — was: {old_lines_summary} @ {item.selling_price} EUR")

        # Reset to the standard category price first — a previous auto-price-
        # correction may have been a band-aid for the OLD (wrong, more
        # expensive) base. The corrected recipe should be re-evaluated from
        # the normal starting price, not carry that inflated price forward.
        item.selling_price = DEMO_PRICE_INCL_TAX_BY_CATEGORY.get(item.category.name, item.selling_price)

        for ri in list(recipe.ingredients):
            db.delete(ri)
        db.flush()

        draft = recipe_engine.build_recipe_draft(spec)
        recipe.procedure = "\n".join(draft.procedure_steps)
        recipe.allergens = draft.allergens

        lines_for_costing: list[RecipeIngredientLine] = []
        for line in draft.lines:
            ingredient = _get_or_create_ingredient(db, line.component_key)
            active_price = next((p for p in ingredient.prices if p.status == "ACTIVE"), None)
            db.add(models.RecipeIngredient(recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=line.quantity, unit=line.unit, slot=line.slot))
            lines_for_costing.append(
                RecipeIngredientLine(
                    ingredient_id=ingredient.id,
                    name=ingredient.name,
                    quantity=line.quantity,
                    unit=line.unit,
                    unit_price=active_price.price if active_price else None,
                    price_status=active_price.status if active_price else "PRICE_MISSING",
                )
            )

        evaluation = evaluate_food_cost(lines_for_costing, item.selling_price, tax_rate=item.tax_rate)
        if evaluation.status.value == "REJECT":
            price_lever = next((s for s in evaluation.suggestions if s["lever"] == "increase_selling_price"), None)
            if price_lever:
                item.selling_price = price_lever["required_selling_price_incl_tax"]
                evaluation = evaluate_food_cost(lines_for_costing, item.selling_price, tax_rate=item.tax_rate)
                item.status = "review"
            else:
                item.status = "needs_review"
        else:
            item.status = "approved" if evaluation.status.value == "OK" else "review"

        recipe.recipe_cost = evaluation.recipe_cost
        recipe.food_cost_ratio = evaluation.ratio
        recipe.food_cost_status = evaluation.status.value
        db.commit()

        new_lines_summary = ", ".join(f"{ri.ingredient.name}:{ri.quantity}{ri.unit}" for ri in recipe.ingredients)
        print(f"  now: {new_lines_summary} — food_cost {evaluation.ratio:.1%} ({evaluation.status.value}), price {item.selling_price} EUR")

        stale_assets = db.query(models.Asset).filter_by(project_id=project_id, menu_item_id=item.id, asset_type="food_packshot").all()
        for asset in stale_assets:
            if asset.file_path and os.path.exists(asset.file_path):
                os.remove(asset.file_path)
                print(f"  removed stale image: {asset.file_path}")
            db.delete(asset)
        db.commit()

    print("\nDone. Corrected items now need fresh images — run generate_menu_visuals again to fill the gaps.")
    db.close()


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.fix_off_format_recipes <project_id>")
        sys.exit(1)
    run(project_id)
