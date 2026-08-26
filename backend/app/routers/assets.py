from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import get_settings
from app.database import get_db
from app.engines import packaging_engine, recipe_engine
from app.engines.asset_engine import AssetSpec, BudgetExceededError, assert_within_budget, generate_asset
from app.providers.ai.openai_provider import IMAGE_COST_ESTIMATE_BY_QUALITY_USD, OpenAIImageProvider
from app.providers.storage import get_asset_storage

router = APIRouter(prefix="/api/projects", tags=["assets"])


@router.post("/{project_id}/assets/generate")
def generate_project_asset(
    project_id: str, menu_item_id: str, quality: str = "low", db: Session = Depends(get_db)
):
    if quality not in IMAGE_COST_ESTIMATE_BY_QUALITY_USD:
        raise HTTPException(400, f"quality must be one of {list(IMAGE_COST_ESTIMATE_BY_QUALITY_USD)}")
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(
            400,
            "OPENAI_API_KEY is not configured. Set it in backend/.env to enable image generation "
            "(see AI_MAX_GENERATIONS_PER_PROJECT_PER_DAY for the spend guardrail).",
        )

    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    menu_item = db.get(models.MenuItem, menu_item_id)
    if not menu_item:
        raise HTTPException(404, "Menu item not found")

    dna = db.query(models.VisualDNA).filter_by(project_id=project_id).order_by(models.VisualDNA.created_at.desc()).first()
    if not dna:
        raise HTTPException(400, "No Visual DNA locked for this project yet — select a creative direction first.")

    today_count = (
        db.query(models.Asset)
        .filter(models.Asset.project_id == project_id)
        .count()
    )
    if today_count >= settings.ai_max_generations_per_project_per_day:
        raise HTTPException(429, "Daily AI generation quota reached for this project.")

    estimated_next_cost = IMAGE_COST_ESTIMATE_BY_QUALITY_USD.get(quality, 0.05)
    try:
        assert_within_budget(db, project_id, estimated_next_cost)
    except BudgetExceededError as exc:
        raise HTTPException(402, str(exc)) from exc

    packaging_fragment = (
        packaging_engine.get_packaging_prompt_fragment(menu_item.packaging_style) if menu_item.packaging_style else ""
    )
    dish_description = ""
    if menu_item.recipe:
        ingredient_lines = [
            {"slot": ri.slot, "ingredient_name": ri.ingredient.name} for ri in menu_item.recipe.ingredients
        ]
        dish_description = recipe_engine.build_dish_visual_description(ingredient_lines)

    spec = AssetSpec(
        asset_type="food_packshot",
        brand_name=project.name,
        product_name=menu_item.name,
        visual_dna=dna.data,
        style_lock=dna.style_lock,
        channel="marketplace",
        packaging_prompt_fragment=packaging_fragment,
        dish_visual_description=dish_description,
        price_text=f"{menu_item.selling_price:.2f}€".replace(".", ","),
        quality=quality,
    )
    image_provider = OpenAIImageProvider()
    storage = get_asset_storage()
    relative_path = f"{project.id}/{menu_item.id}-v1.png"

    try:
        saved_path, result = generate_asset(spec, image_provider, storage, relative_path)
    except Exception as exc:  # noqa: BLE001 - surface a clean error, not a raw 500 traceback; no charge => no ledger entry
        raise HTTPException(502, f"Image generation failed: {exc}") from exc

    asset = models.Asset(
        project_id=project.id,
        asset_type="food_packshot",
        menu_item_id=menu_item.id,
        channel="marketplace",
        file_path=saved_path,
        prompt=result.raw.get("prompt", ""),
        provider=result.provider,
        model=result.model,
        cost_estimate_usd=result.cost_estimate_usd,
        status="generated",
        version=1,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    # Append-only ledger entry — never removed even if this Asset is later
    # deleted, because the real OpenAI charge already happened regardless.
    from app.engines.asset_engine import log_ai_generation

    log_ai_generation(db, project.id, result.provider, result.model, "image", result.cost_estimate_usd)

    return {"asset_id": asset.id, "file_path": asset.file_path, "status": asset.status, "cost_estimate_usd": asset.cost_estimate_usd}


@router.post("/{project_id}/logo/generate")
def generate_project_logo(project_id: str, quality: str = "low", db: Session = Depends(get_db)):
    """Onboarding step: generates ONE low-cost logo preview per call — the
    client reviews 2-3 before picking (same preview-before-commit rule as
    every other visual), never an unlimited retry loop."""
    settings = get_settings()
    if not settings.openai_api_key:
        raise HTTPException(400, "OPENAI_API_KEY is not configured. Set it in backend/.env to enable logo generation.")
    if quality not in IMAGE_COST_ESTIMATE_BY_QUALITY_USD:
        raise HTTPException(400, f"quality must be one of {list(IMAGE_COST_ESTIMATE_BY_QUALITY_USD)}")

    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    dna = db.query(models.VisualDNA).filter_by(project_id=project_id).order_by(models.VisualDNA.created_at.desc()).first()
    if not dna:
        raise HTTPException(400, "No Visual DNA locked for this project yet — select a creative direction first.")

    existing_previews = db.query(models.Asset).filter_by(project_id=project_id, asset_type="logo").count()
    if existing_previews >= 3:
        raise HTTPException(429, "Already generated 3 logo previews for this project — pick one before generating more.")

    estimated_next_cost = IMAGE_COST_ESTIMATE_BY_QUALITY_USD.get(quality, 0.05)
    try:
        assert_within_budget(db, project_id, estimated_next_cost)
    except BudgetExceededError as exc:
        raise HTTPException(402, str(exc)) from exc

    spec = AssetSpec(
        asset_type="logo",
        brand_name=project.name,
        product_name=None,
        visual_dna=dna.data,
        style_lock=dna.style_lock,
        channel="brand",
        include_typography=False,
        quality=quality,
    )
    image_provider = OpenAIImageProvider()
    storage = get_asset_storage()
    version = existing_previews + 1
    relative_path = f"{project.id}/logo-v{version}.png"

    try:
        saved_path, result = generate_asset(spec, image_provider, storage, relative_path)
    except Exception as exc:  # noqa: BLE001 - clean error, no charge => no ledger entry
        raise HTTPException(502, f"Logo generation failed: {exc}") from exc

    asset = models.Asset(
        project_id=project.id,
        asset_type="logo",
        menu_item_id=None,
        channel="brand",
        file_path=saved_path,
        prompt=result.raw.get("prompt", ""),
        provider=result.provider,
        model=result.model,
        cost_estimate_usd=result.cost_estimate_usd,
        status="generated",
        version=version,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    from app.engines.asset_engine import log_ai_generation

    log_ai_generation(db, project.id, result.provider, result.model, "image", result.cost_estimate_usd)

    return {"asset_id": asset.id, "file_path": asset.file_path, "status": asset.status, "cost_estimate_usd": asset.cost_estimate_usd}


@router.get("/{project_id}/logo/options")
def list_logo_options(project_id: str, db: Session = Depends(get_db)):
    assets = db.query(models.Asset).filter_by(project_id=project_id, asset_type="logo").all()
    return [
        {"id": a.id, "file_path": a.file_path, "status": a.status, "cost_estimate_usd": a.cost_estimate_usd}
        for a in assets
    ]


@router.post("/{project_id}/logo/select")
def select_project_logo(project_id: str, body: schemas.LogoSelectionIn, db: Session = Depends(get_db)):
    """Locks in the client's chosen logo preview as the brand's official
    mark — subsequent onboarding steps and the dashboard reference this."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    asset = db.get(models.Asset, body.asset_id)
    if not asset or asset.project_id != project_id or asset.asset_type != "logo":
        raise HTTPException(404, "Logo asset not found")
    project.logo_asset_id = asset.id
    db.commit()
    return {"project_id": project.id, "logo_asset_id": project.logo_asset_id}


@router.get("/{project_id}/assets")
def list_project_assets(project_id: str, db: Session = Depends(get_db)):
    assets = db.query(models.Asset).filter_by(project_id=project_id).all()
    return [
        {
            "id": a.id,
            "asset_type": a.asset_type,
            "menu_item_id": a.menu_item_id,
            "file_path": a.file_path,
            "status": a.status,
            "cost_estimate_usd": a.cost_estimate_usd,
        }
        for a in assets
    ]


@router.get("/{project_id}/assets/{asset_id}/file")
def get_asset_file(project_id: str, asset_id: str, db: Session = Depends(get_db)):
    """Serves the actual image bytes so the dashboard can render it inline
    — file_path is a server-local path, never exposed to the client as-is."""
    import os

    asset = db.get(models.Asset, asset_id)
    if not asset or asset.project_id != project_id:
        raise HTTPException(404, "Asset not found")
    if not asset.file_path or not os.path.exists(asset.file_path):
        raise HTTPException(404, "Image file not found on disk")
    return FileResponse(asset.file_path, media_type="image/png")


@router.delete("/{project_id}/assets/{asset_id}")
def delete_project_asset(project_id: str, asset_id: str, db: Session = Depends(get_db)):
    """Lets the client discard a stale/unwanted image without regenerating
    it — part of the keep/replace/delete choice offered before any batch
    (re)generation (explicit user request)."""
    import os

    asset = db.get(models.Asset, asset_id)
    if not asset or asset.project_id != project_id:
        raise HTTPException(404, "Asset not found")
    if asset.file_path and os.path.exists(asset.file_path):
        os.remove(asset.file_path)
    db.delete(asset)
    db.commit()
    return {"deleted": asset_id}
