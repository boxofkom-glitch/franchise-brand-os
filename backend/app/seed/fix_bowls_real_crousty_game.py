"""One-off: realigns the 6 bowls with the verified real "riz crousty"
pattern (Tasty Crousty's own recipe + Crousty Game's actual build-your-own
menu — see menu_engine.urban_crousty_bowl_specs docstring): breaded/fried
protein FORMAT (tenders/nuggets/cordon bleu/fish pané) + sauce as the
variant drivers, never beef, on rice.

Existing images are NOT deleted (they may still be a fair preview of the
photography style even if the exact filling changed) — they're flagged
status="regenerating" so the client can see at a glance which visuals no
longer match their recipe and decide whether/when to spend budget on a
fresh one, per the user's explicit "validate the menu before generating"
rule.

Usage: python -m app.seed.fix_bowls_real_crousty_game <project_id>
"""

import sys

from app.database import SessionLocal
from app import models
from app.engines import menu_engine, recipe_engine
from app.engines.cost_engine import RecipeIngredientLine, evaluate_food_cost
from app.engines.project_engine import DEMO_PRICE_INCL_TAX_BY_CATEGORY, _get_or_create_ingredient

# Old name -> new spec name, so we can match+rename in place rather than
# delete+recreate (keeps the MenuItem id stable, which asset_engine's
# images and any external references key off of).
OLD_TO_NEW_NAME = {
    "The Original": "The Original",
    "Fire Crispy": "Fire Crispy",
    "Teriyaki Crunch": "Soja Crunch",
    "Garlic Pepper": "BBQ Cordon",
    "Beef Urban": "Fish Algérienne",
    "Curry Urban": "Fish Algérienne",  # in case an earlier partial fix already renamed it
    "Crispy Veggie": "Crispy Veggie",
}


def run(project_id: str):
    db = SessionLocal()
    project = db.get(models.Project, project_id)
    if not project:
        print(f"No project with id {project_id}")
        return

    specs_by_name = {s.name: s for s in menu_engine.urban_crousty_bowl_specs()}
    bowls_cat = db.query(models.MenuCategory).filter_by(project_id=project_id, name="bowls").first()
    if not bowls_cat:
        print("No bowls category found.")
        return

    existing_items = db.query(models.MenuItem).filter_by(category_id=bowls_cat.id).all()

    for item in existing_items:
        new_name = OLD_TO_NEW_NAME.get(item.name, item.name)
        spec = specs_by_name.get(new_name)
        if not spec:
            print(f"No spec for '{item.name}' -> '{new_name}', skipping.")
            continue

        old_summary = ", ".join(f"{ri.ingredient.name}" for ri in item.recipe.ingredients)
        item.name = new_name
        item.description = spec.description_hint
        item.selling_price = DEMO_PRICE_INCL_TAX_BY_CATEGORY["bowls"]

        recipe = item.recipe
        for ri in list(recipe.ingredients):
            db.delete(ri)
        db.flush()

        draft = recipe_engine.build_recipe_draft(spec)
        recipe.procedure = "\n".join(draft.procedure_steps)
        recipe.allergens = draft.allergens

        lines: list[RecipeIngredientLine] = []
        for line in draft.lines:
            ingredient = _get_or_create_ingredient(db, line.component_key)
            active_price = next((p for p in ingredient.prices if p.status == "ACTIVE"), None)
            db.add(models.RecipeIngredient(recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=line.quantity, unit=line.unit, slot=line.slot))
            lines.append(
                RecipeIngredientLine(
                    ingredient_id=ingredient.id, name=ingredient.name, quantity=line.quantity, unit=line.unit,
                    unit_price=active_price.price if active_price else None,
                    price_status=active_price.status if active_price else "PRICE_MISSING",
                )
            )

        evaluation = evaluate_food_cost(lines, item.selling_price, tax_rate=item.tax_rate)
        if evaluation.status.value == "REJECT":
            lever = next((s for s in evaluation.suggestions if s["lever"] == "increase_selling_price"), None)
            if lever:
                item.selling_price = lever["required_selling_price_incl_tax"]
                evaluation = evaluate_food_cost(lines, item.selling_price, tax_rate=item.tax_rate)
                item.status = "review"
            else:
                item.status = "needs_review"
        else:
            item.status = "approved" if evaluation.status.value == "OK" else "review"

        recipe.recipe_cost = evaluation.recipe_cost
        recipe.food_cost_ratio = evaluation.ratio
        recipe.food_cost_status = evaluation.status.value
        recipe.version += 1

        stale_assets = db.query(models.Asset).filter_by(menu_item_id=item.id, asset_type="food_packshot").all()
        for asset in stale_assets:
            asset.status = "regenerating"

        db.commit()
        new_summary = ", ".join(f"{ri.ingredient.name}" for ri in recipe.ingredients)
        print(f"'{new_name}': [{old_summary}] -> [{new_summary}] — {item.selling_price} EUR, food cost {evaluation.ratio:.1%} ({evaluation.status.value}), {len(stale_assets)} image(s) flagged for regeneration")

    db.close()


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.fix_bowls_real_crousty_game <project_id>")
        sys.exit(1)
    run(project_id)
