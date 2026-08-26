"""One-off correction: replaces the old thematic sides/drinks (Crispy Rice
Bites, Sesame Slaw, Iced Yuzu Tea, Sparkling Lychee, Jasmine Cold Brew,
Still Water) with the real, universal French street-food catalog (nems,
tenders, mozza sticks, fries, canned sodas, water) — explicit user
instruction: sides/drinks are near-identical across concepts, list the real
common ones, don't invent thematic items.

Deletes the old MenuItem/Recipe/RecipeIngredient/Asset rows (removing their
image files too) and creates the new items+recipes with cost computed, but
does NOT generate images for the new items — image spend requires an
explicit go-ahead per the user's budget rule.

Usage: python -m app.seed.fix_sides_and_drinks <project_id>
"""

import os
import sys

from app.database import SessionLocal
from app import models
from app.engines import menu_engine, recipe_engine
from app.engines.cost_engine import RecipeIngredientLine, evaluate_food_cost
from app.engines.project_engine import DEMO_PRICE_INCL_TAX_BY_CATEGORY, _get_or_create_ingredient

OLD_NAMES_TO_REMOVE = {
    "Crispy Rice Bites",
    "Sesame Slaw",
    "Iced Yuzu Tea",
    "Sparkling Lychee",
    "Jasmine Cold Brew",
    "Still Water",
}


def run(project_id: str):
    db = SessionLocal()
    project = db.get(models.Project, project_id)
    if not project:
        print(f"No project with id {project_id}")
        return

    old_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id, models.MenuItem.name.in_(OLD_NAMES_TO_REMOVE))
        .all()
    )
    removed_spend = 0.0
    for item in old_items:
        assets = db.query(models.Asset).filter_by(project_id=project_id, menu_item_id=item.id).all()
        for asset in assets:
            if asset.file_path and os.path.exists(asset.file_path):
                os.remove(asset.file_path)
            removed_spend += asset.cost_estimate_usd
            db.delete(asset)
        print(f"Removing old item '{item.name}'")
        db.delete(item)  # cascades to recipe + recipe_ingredients
    db.commit()
    print(f"Removed {len(old_items)} old items, freeing ${removed_spend:.2f} of recorded spend.")

    sides_cat = db.query(models.MenuCategory).filter_by(project_id=project_id, name="sides").first()
    drinks_cat = db.query(models.MenuCategory).filter_by(project_id=project_id, name="drinks").first()

    new_specs = [
        s for s in menu_engine.urban_crousty_menu_specs()
        if s.category in ("sides", "drinks") and s.name not in OLD_NAMES_TO_REMOVE
    ]

    created = []
    for spec in new_specs:
        category_row = sides_cat if spec.category == "sides" else drinks_cat
        price_incl_tax = DEMO_PRICE_INCL_TAX_BY_CATEGORY.get(spec.category, 5.0)

        menu_item = models.MenuItem(
            category_id=category_row.id, name=spec.name, description=spec.description_hint,
            selling_price=price_incl_tax, tax_rate=0.10, status="draft",
        )
        db.add(menu_item)
        db.flush()

        draft = recipe_engine.build_recipe_draft(spec)
        recipe = models.Recipe(
            menu_item_id=menu_item.id, yield_portions=draft.yield_portions,
            procedure="\n".join(draft.procedure_steps), allergens=draft.allergens, status="draft",
        )
        db.add(recipe)
        db.flush()

        lines_for_costing: list[RecipeIngredientLine] = []
        for line in draft.lines:
            ingredient = _get_or_create_ingredient(db, line.component_key)
            active_price = next((p for p in ingredient.prices if p.status == "ACTIVE"), None)
            db.add(models.RecipeIngredient(recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=line.quantity, unit=line.unit, slot=line.slot))
            lines_for_costing.append(
                RecipeIngredientLine(
                    ingredient_id=ingredient.id, name=ingredient.name, quantity=line.quantity, unit=line.unit,
                    unit_price=active_price.price if active_price else None,
                    price_status=active_price.status if active_price else "PRICE_MISSING",
                )
            )

        evaluation = evaluate_food_cost(lines_for_costing, price_incl_tax, tax_rate=0.10)
        if evaluation.status.value == "REJECT":
            price_lever = next((s for s in evaluation.suggestions if s["lever"] == "increase_selling_price"), None)
            if price_lever:
                menu_item.selling_price = price_lever["required_selling_price_incl_tax"]
                evaluation = evaluate_food_cost(lines_for_costing, menu_item.selling_price, tax_rate=0.10)
                menu_item.status = "review"
            else:
                menu_item.status = "needs_review"
        else:
            menu_item.status = "approved" if evaluation.status.value == "OK" else "review"

        recipe.recipe_cost = evaluation.recipe_cost
        recipe.food_cost_ratio = evaluation.ratio
        recipe.food_cost_status = evaluation.status.value
        db.commit()
        created.append((menu_item.name, menu_item.selling_price, evaluation.ratio, evaluation.status.value))

    print(f"\nCreated {len(created)} real sides/drinks (no images generated yet):")
    for name, price, ratio, status in created:
        print(f"  {name} — {price} EUR — food cost {ratio:.1%} ({status})")

    db.close()


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.fix_sides_and_drinks <project_id>")
        sys.exit(1)
    run(project_id)
