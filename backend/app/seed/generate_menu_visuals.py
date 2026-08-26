"""Generates one food_packshot hero image per menu item, using the
project's CONFIRMED Visual DNA (the direction the client actually picked —
brief section 42: "Une fois choisie: Visual DNA verrouillé"). Stops safely
if the per-project spend cap would be exceeded (assert_within_budget).

Usage: python -m app.seed.generate_menu_visuals <project_id> [max_items]
"""

import sys

from app.database import SessionLocal
from app import models
from app.engines.asset_engine import AssetSpec, BudgetExceededError, assert_within_budget, generate_asset
from app.providers.ai.openai_provider import OpenAIImageProvider
from app.providers.storage import get_asset_storage


def run(project_id: str, max_items: int | None = None):
    db = SessionLocal()
    project = db.get(models.Project, project_id)
    if not project:
        print(f"No project with id {project_id}")
        return []

    dna = db.query(models.VisualDNA).filter_by(project_id=project_id).order_by(models.VisualDNA.created_at.desc()).first()
    if not dna:
        print("No Visual DNA locked yet — select a creative direction first.")
        return []

    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id)
        .all()
    )
    # Skip items that already have a food_packshot asset — safe to re-run.
    existing_item_ids = {
        a.menu_item_id
        for a in db.query(models.Asset).filter_by(project_id=project_id, asset_type="food_packshot").all()
    }
    todo = [i for i in menu_items if i.id not in existing_item_ids]
    if max_items:
        todo = todo[:max_items]

    image_provider = OpenAIImageProvider()
    storage = get_asset_storage()
    results = []

    for item in todo:
        try:
            assert_within_budget(db, project_id, 0.04)
        except BudgetExceededError as exc:
            print(f"BUDGET CAP REACHED before '{item.name}': {exc}")
            break

        spec = AssetSpec(
            asset_type="food_packshot",
            brand_name=project.name,
            product_name=item.name,
            visual_dna=dna.data,
            style_lock=dna.style_lock,
            channel="marketplace",
        )
        print(f"Generating '{item.name}'...")
        relative_path = f"{project.id}/{item.id}-v1.png"
        try:
            saved_path, result = generate_asset(spec, image_provider, storage, relative_path)
        except Exception as exc:  # noqa: BLE001 - keep going through the rest of the menu
            print(f"  FAILED: {exc}")
            continue

        asset = models.Asset(
            project_id=project.id,
            asset_type="food_packshot",
            menu_item_id=item.id,
            channel="marketplace",
            file_path=saved_path,
            provider=result.provider,
            model=result.model,
            cost_estimate_usd=result.cost_estimate_usd,
            status="generated",
            version=1,
        )
        db.add(asset)
        db.commit()
        results.append((item.name, saved_path, result.cost_estimate_usd))
        print(f"  -> {saved_path} (${result.cost_estimate_usd:.2f})")

    total = sum(r[2] for r in results)
    print(f"\nDone. {len(results)} image(s) generated this run. Spend this run: ${total:.2f}")
    db.close()
    return results


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    max_items = int(sys.argv[2]) if len(sys.argv) > 2 else None
    if not project_id:
        print("Usage: python -m app.seed.generate_menu_visuals <project_id> [max_items]")
        sys.exit(1)
    run(project_id, max_items)
