"""Generates ONE low-cost preview image per creative direction (A/B/C) for
a project's hero dish, so the client can visually pick a direction BEFORE
the full menu/marketplace catalog gets generated in that style — avoids
spending the image budget on a direction nobody wants (explicit user
request: "montre 2-3 DA visuel, puis suivant le client on continue avec
celle choisie").

Respects the hard per-project spend cap (assert_within_budget,
AI_MAX_SPEND_USD_PER_PROJECT, ~1 EUR per the user's explicit rule).

Usage: python -m app.seed.generate_direction_previews <project_id>
"""

import sys

from app.database import SessionLocal
from app import models
from app.engines import visual_intelligence
from app.engines.asset_engine import AssetSpec, BudgetExceededError, assert_within_budget, generate_asset
from app.providers.ai.openai_provider import OpenAIImageProvider
from app.providers.storage import get_asset_storage

HERO_ITEM_NAME = "The Original"


def run(project_id: str):
    db = SessionLocal()
    project = db.get(models.Project, project_id)
    if not project:
        print(f"No project with id {project_id}")
        return

    directions = db.query(models.VisualDirection).filter_by(project_id=project_id).all()
    if not directions:
        print("No visual directions found for this project — run the pipeline first.")
        return

    hero_item = (
        db.query(models.MenuItem)
        .filter(models.MenuItem.name == HERO_ITEM_NAME)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id)
        .first()
    )
    hero_name = hero_item.name if hero_item else project.name

    image_provider = OpenAIImageProvider()
    storage = get_asset_storage()
    results = []

    for direction in directions:
        direction_obj = visual_intelligence.CreativeDirection(
            code=direction.code,
            name=direction.name,
            description=direction.description,
            palette=direction.palette,
            typography=direction.typography,
            photography=direction.photography,
            trend_score=visual_intelligence.TrendScore(
                **{k: v for k, v in direction.trend_score.items() if k != "average"}
            ),
        )
        style_lock = visual_intelligence.build_style_lock(direction_obj)

        estimated_cost = 0.04
        try:
            assert_within_budget(db, project_id, estimated_cost)
        except BudgetExceededError as exc:
            print(f"BUDGET CAP REACHED before direction {direction.code}: {exc}")
            break

        spec = AssetSpec(
            asset_type="direction_preview",
            brand_name=project.name,
            product_name=hero_name,
            visual_dna={"palette": direction.palette, "typography": direction.typography, "photography": direction.photography},
            style_lock=style_lock,
            channel=f"direction_preview_{direction.code}",
        )

        print(f"Generating preview for direction {direction.code} ({direction.name})...")
        relative_path = f"{project.id}/direction-preview-{direction.code}.png"
        saved_path, result = generate_asset(spec, image_provider, storage, relative_path)

        asset = models.Asset(
            project_id=project.id,
            asset_type="direction_preview",
            channel=f"direction_preview_{direction.code}",
            file_path=saved_path,
            provider=result.provider,
            model=result.model,
            cost_estimate_usd=result.cost_estimate_usd,
            status="review",
            version=1,
        )
        db.add(asset)
        db.commit()
        results.append((direction.code, direction.name, saved_path, result.cost_estimate_usd))
        print(f"  -> saved {saved_path} (${result.cost_estimate_usd:.2f})")

    total_spend = sum(r[3] for r in results)
    print(f"\nDone. {len(results)} preview(s) generated. Total spend this run: ${total_spend:.2f}")
    for code, name, path, cost in results:
        print(f"  {code} — {name}: {path}")

    db.close()
    return results


if __name__ == "__main__":
    project_id = sys.argv[1] if len(sys.argv) > 1 else None
    if not project_id:
        print("Usage: python -m app.seed.generate_direction_previews <project_id>")
        sys.exit(1)
    run(project_id)
