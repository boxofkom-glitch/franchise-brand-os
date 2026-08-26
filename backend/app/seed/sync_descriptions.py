"""One-off: syncs MenuItem.description from the current (now French)
menu_engine specs, by name match. Touches ONLY the description field —
recipes/costs/images are untouched, so this is free and safe to re-run.

Usage: python -m app.seed.sync_descriptions <project_id>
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
        if spec and item.description != spec.description_hint:
            item.description = spec.description_hint
            updated += 1
    db.commit()
    print(f"Synced {updated} description(s).")
    db.close()


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.sync_descriptions <project_id>")
        sys.exit(1)
    run(project_id)
