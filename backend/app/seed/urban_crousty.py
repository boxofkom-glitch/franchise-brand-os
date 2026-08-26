"""Seeds the Urban Crousty demo project end-to-end through the real
pipeline (project_engine), exactly like a client submitting the 4-question
brief would trigger. Run with:

    python -m app.seed.urban_crousty

from backend/, with the venv active. Uses OPENAI_API_KEY from .env if
present (real AI copy + optionally a generated hero image); otherwise runs
fully on the deterministic fallback path.
"""

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app import models
from app.engines import project_engine
from app.engines.asset_engine import AssetSpec, generate_asset
from app.providers.ai.openai_provider import OpenAIImageProvider, OpenAITextProvider
from app.providers.storage import get_asset_storage


def run():
    Base.metadata.create_all(bind=engine)
    settings = get_settings()
    db = SessionLocal()

    existing = db.query(models.Project).filter_by(name="Urban Crousty").first()
    if existing:
        print(f"Urban Crousty already exists (project_id={existing.id}). Skipping re-seed.")
        db.close()
        return existing.id

    project = models.Project(
        name="Urban Crousty",
        food_category="asian_street_food",
        ambiance="urban, bold, tactile, premium accessible — asian street food built for delivery and click & collect",
        palette_choice="urban_lime",
        country="FR",
        status="running",
        progress={},
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    text_provider = OpenAITextProvider() if settings.openai_api_key else None

    print("Running full pipeline (concept -> market -> directions -> visual DNA -> brand -> menu -> recipes -> costing)...")
    project_engine.run_full_pipeline(db, project, text_provider)
    project.status = "generated"
    db.commit()
    print(f"Pipeline complete. project_id={project.id}")

    rejected = [w for w in project.workflow_runs if w.step == "costing" and w.status == "blocked"]
    if rejected:
        print("WARNING: one or more recipes exceeded the 30% food cost ceiling and were flagged needs_review.")
    else:
        print("All recipes are within the food cost ceiling.")

    if settings.openai_api_key:
        print("OPENAI_API_KEY detected — generating one demo hero image for 'The Original'...")
        menu_item = (
            db.query(models.MenuItem)
            .filter(models.MenuItem.name == "The Original")
            .first()
        )
        dna = db.query(models.VisualDNA).filter_by(project_id=project.id).order_by(models.VisualDNA.created_at.desc()).first()
        if menu_item and dna:
            spec = AssetSpec(
                asset_type="food_packshot",
                brand_name=project.name,
                product_name=menu_item.name,
                visual_dna=dna.data,
                style_lock=dna.style_lock,
                channel="marketplace",
            )
            try:
                saved_path, result = generate_asset(
                    spec, OpenAIImageProvider(), get_asset_storage(), f"{project.id}/{menu_item.id}-v1.png"
                )
                asset = models.Asset(
                    project_id=project.id,
                    asset_type="food_packshot",
                    menu_item_id=menu_item.id,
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
                print(f"Image generated: {saved_path}")
            except Exception as exc:  # noqa: BLE001
                print(f"Image generation failed (continuing without it): {exc}")
    else:
        print("No OPENAI_API_KEY set — skipping image generation. Concept/brand/menu copy used deterministic fallback text.")

    db.close()
    return project.id


if __name__ == "__main__":
    run()
