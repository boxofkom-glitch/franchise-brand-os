"""One-off backfill: sets RecipeIngredient.slot (added after the table
already had data) by matching each line's ingredient name back to the slot
it fills in the item's known MenuItemSpec. Read-only w.r.t. cost/price —
only touches the new `slot` metadata column, nothing recipe QA depends on.

Usage: python -m app.seed.backfill_recipe_slots <project_id>
"""

import sys

from app.database import SessionLocal
from app import models
from app.engines import menu_engine


def run(project_id: str):
    db = SessionLocal()
    specs_by_name = {s.name: s for s in menu_engine.urban_crousty_menu_specs()}

    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id)
        .all()
    )

    updated = 0
    for item in menu_items:
        spec = specs_by_name.get(item.name)
        if not spec or not item.recipe:
            continue
        component_to_slot = {v: k for k, v in spec.components.items()}
        for ri in item.recipe.ingredients:
            slot = component_to_slot.get(ri.ingredient.name)
            if slot and ri.slot != slot:
                ri.slot = slot
                updated += 1
    db.commit()
    print(f"Backfilled slot on {updated} recipe_ingredient rows.")
    db.close()


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.backfill_recipe_slots <project_id>")
        sys.exit(1)
    run(project_id)
