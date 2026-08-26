from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.config import get_settings
from app.database import get_db
from app.engines import menu_engine, packaging_engine, project_engine, recipe_engine, reference_library, visual_intelligence
from app.engines.cost_engine import RecipeIngredientLine, aggregate_allergens, evaluate_food_cost
from app.providers.ai.openai_provider import OpenAITextProvider

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _get_text_provider():
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    return OpenAITextProvider()


@router.post("", response_model=schemas.ProjectOut)
def create_project(brief: schemas.BriefIn, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    project = models.Project(
        name=brief.name,
        food_category=brief.food_category,
        ambiance=brief.ambiance,
        palette_choice=brief.palette_choice,
        country=brief.country,
        status="running",
        progress={},
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    text_provider = _get_text_provider()
    try:
        project_engine.run_full_pipeline(db, project, text_provider)
        project.status = "generated"
    except Exception as exc:  # noqa: BLE001 - surface pipeline failure on the project, don't hide it
        project.status = "failed"
        run = models.WorkflowRun(project_id=project.id, step="pipeline", status="failed", detail={"error": str(exc)})
        db.add(run)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[schemas.ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return db.query(models.Project).order_by(models.Project.created_at.desc()).all()


@router.get("/{project_id}", response_model=schemas.ProjectOut)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


@router.get("/{project_id}/menu")
def get_menu(project_id: str, db: Session = Depends(get_db)):
    categories = db.query(models.MenuCategory).filter_by(project_id=project_id).order_by(models.MenuCategory.sort_order).all()
    out = []
    for cat in categories:
        items = []
        for item in cat.items:
            recipe = item.recipe
            items.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "description": item.description,
                    "selling_price": item.selling_price,
                    "status": item.status,
                    "packaging_style": item.packaging_style,
                    "recipe": {
                        "recipe_cost": recipe.recipe_cost if recipe else None,
                        "food_cost_ratio": recipe.food_cost_ratio if recipe else None,
                        "food_cost_status": recipe.food_cost_status if recipe else None,
                        "allergens": recipe.allergens if recipe else [],
                        "procedure": recipe.procedure if recipe else "",
                        "ingredients": [
                            {"slot": ri.slot, "ingredient_name": ri.ingredient.name, "quantity": ri.quantity, "unit": ri.unit}
                            for ri in recipe.ingredients
                        ]
                        if recipe
                        else [],
                    }
                    if recipe
                    else None,
                }
            )
        out.append({"category": cat.name, "items": items})
    return out


@router.get("/{project_id}/visual-directions")
def get_visual_directions(project_id: str, db: Session = Depends(get_db)):
    directions = db.query(models.VisualDirection).filter_by(project_id=project_id).all()
    return [
        {
            "code": d.code,
            "name": d.name,
            "description": d.description,
            "palette": d.palette,
            "typography": d.typography,
            "photography": d.photography,
            "trend_score": d.trend_score,
            "selected": d.selected,
        }
        for d in directions
    ]


@router.post("/{project_id}/visual-directions/{code}/select")
def select_visual_direction(project_id: str, code: str, db: Session = Depends(get_db)):
    directions = db.query(models.VisualDirection).filter_by(project_id=project_id).all()
    target = next((d for d in directions if d.code == code), None)
    if not target:
        raise HTTPException(404, "Direction not found")
    for d in directions:
        d.selected = d.id == target.id
    db.commit()

    project = db.get(models.Project, project_id)
    text_provider = _get_text_provider()
    dna = project_engine._run_visual_dna(db, project, directions)
    project_engine._run_brand(db, project, dna, text_provider)
    return {"selected": code, "visual_dna_id": dna.id}


@router.get("/{project_id}/concept")
def get_concept(project_id: str, db: Session = Depends(get_db)):
    concept = db.query(models.Concept).filter_by(project_id=project_id).order_by(models.Concept.version.desc()).first()
    if not concept:
        raise HTTPException(404, "Concept not found")
    return {
        "positioning": concept.positioning,
        "target_audience": concept.target_audience,
        "promise": concept.promise,
        "differentiation": concept.differentiation,
        "brand_tone": concept.brand_tone,
        "range_architecture": concept.range_architecture,
        "market_research": concept.market_research,
    }


@router.get("/{project_id}/brand")
def get_brand(project_id: str, db: Session = Depends(get_db)):
    brand = db.query(models.BrandVersion).filter_by(project_id=project_id).order_by(models.BrandVersion.created_at.desc()).first()
    if not brand:
        raise HTTPException(404, "Brand not found")
    return {
        "version": brand.version,
        "status": brand.status,
        "logo_concept": brand.logo_concept,
        "naming_rationale": brand.naming_rationale,
        "voice_and_tone": brand.voice_and_tone,
        "guidelines": brand.guidelines,
    }


@router.get("/{project_id}/component-options")
def get_component_options(project_id: str, db: Session = Depends(get_db)):
    """Everything the client can pick from by clicking, per slot — no
    typing required to build or edit a recipe (explicit user request)."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return {
        "category_library": menu_engine.get_component_library(project.food_category),
        "universal_catalogs": menu_engine.get_universal_catalogs(),
    }


_CATALOG_BY_CATEGORY = {
    "sides": menu_engine.UNIVERSAL_SIDES_CATALOG,
    "drinks": menu_engine.UNIVERSAL_DRINKS_CATALOG,
    "desserts": menu_engine.UNIVERSAL_DESSERTS_CATALOG,
}


@router.post("/{project_id}/menu/customize-extras")
def customize_extras(project_id: str, body: schemas.CustomizeExtrasIn, db: Session = Depends(get_db)):
    """The client picks exactly which sides/drinks/desserts go on the menu
    from the real catalog (explicit user instruction: don't decide for
    them). Syncs the DB to match: existing items still chosen are left
    untouched (keeps their image if any); items no longer chosen are
    removed (and their image file); newly chosen items are created with a
    computed cost but NO image — image generation is a separate, deliberate
    step the client triggers once they've validated the menu."""
    import os

    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    chosen_by_category = {"sides": body.sides, "drinks": body.drinks, "desserts": body.desserts}
    summary = {"kept": [], "added": [], "removed": []}

    for category, chosen_keys in chosen_by_category.items():
        catalog_lookup = {key: name for name, key in _CATALOG_BY_CATEGORY[category]}
        cat_row = db.query(models.MenuCategory).filter_by(project_id=project_id, name=category).first()
        if not cat_row:
            cat_row = models.MenuCategory(project_id=project_id, name=category, sort_order=99)
            db.add(cat_row)
            db.flush()

        existing_items = db.query(models.MenuItem).filter_by(category_id=cat_row.id).all()
        existing_by_key: dict[str, models.MenuItem] = {}
        for item in existing_items:
            if not item.recipe:
                continue
            unit_line = next((ri for ri in item.recipe.ingredients if ri.slot == "unit_item"), None)
            if unit_line:
                existing_by_key[unit_line.ingredient.name] = item

        chosen_set = set(chosen_keys)
        for key, item in existing_by_key.items():
            if key not in chosen_set:
                for asset in db.query(models.Asset).filter_by(menu_item_id=item.id).all():
                    if asset.file_path and os.path.exists(asset.file_path):
                        os.remove(asset.file_path)
                    db.delete(asset)
                db.delete(item)
                summary["removed"].append(item.name)

        for key in chosen_set:
            if key in existing_by_key:
                summary["kept"].append(existing_by_key[key].name)
                continue
            name = catalog_lookup.get(key, key.replace("_", " ").title())
            spec = menu_engine.build_catalog_item_spec(category, name, key)
            price_incl_tax = project_engine.DEMO_PRICE_INCL_TAX_BY_CATEGORY.get(category, 5.0)

            menu_item = models.MenuItem(
                category_id=cat_row.id, name=name, description="", selling_price=price_incl_tax, tax_rate=0.10, status="draft"
            )
            db.add(menu_item)
            db.flush()

            draft = recipe_engine.build_recipe_draft(spec)
            recipe = models.Recipe(
                menu_item_id=menu_item.id, yield_portions=1, procedure="\n".join(draft.procedure_steps),
                allergens=draft.allergens, status="draft",
            )
            db.add(recipe)
            db.flush()

            lines: list[RecipeIngredientLine] = []
            for line in draft.lines:
                ingredient = project_engine._get_or_create_ingredient(db, line.component_key)
                active_price = next((p for p in ingredient.prices if p.status == "ACTIVE"), None)
                db.add(models.RecipeIngredient(recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=line.quantity, unit=line.unit, slot=line.slot))
                lines.append(
                    RecipeIngredientLine(
                        ingredient_id=ingredient.id, name=ingredient.name, quantity=line.quantity, unit=line.unit,
                        unit_price=active_price.price if active_price else None,
                        price_status=active_price.status if active_price else "PRICE_MISSING",
                    )
                )
            evaluation = evaluate_food_cost(lines, price_incl_tax, tax_rate=0.10)
            if evaluation.status.value == "REJECT":
                lever = next((s for s in evaluation.suggestions if s["lever"] == "increase_selling_price"), None)
                if lever:
                    menu_item.selling_price = lever["required_selling_price_incl_tax"]
                    evaluation = evaluate_food_cost(lines, menu_item.selling_price, tax_rate=0.10)
                    menu_item.status = "review"
                else:
                    menu_item.status = "needs_review"
            else:
                menu_item.status = "approved" if evaluation.status.value == "OK" else "review"
            recipe.recipe_cost = evaluation.recipe_cost
            recipe.food_cost_ratio = evaluation.ratio
            recipe.food_cost_status = evaluation.status.value
            summary["added"].append(name)

    db.commit()
    return summary


@router.patch("/{project_id}/menu-items/{item_id}/recipe")
def swap_recipe_component(project_id: str, item_id: str, body: schemas.RecipeSwapIn, db: Session = Depends(get_db)):
    """Client-driven recipe edit: swap ONE slot's component (e.g. sauce:
    teriyaki -> sauce:curry) via a picker, never free text. Cost/allergens
    are always recomputed by cost_engine — the client picks, the code
    calculates (brief section 4)."""
    item = db.get(models.MenuItem, item_id)
    if not item or item.category.project_id != project_id:
        raise HTTPException(404, "Menu item not found")
    recipe = item.recipe
    if not recipe:
        raise HTTPException(404, "This item has no recipe yet")

    ingredient = project_engine._get_or_create_ingredient(db, body.component_key)
    existing_line = next((ri for ri in recipe.ingredients if ri.slot == body.slot), None)
    if existing_line:
        existing_line.ingredient_id = ingredient.id
    else:
        qty = recipe_engine.DEFAULT_GRAMMAGE.get(body.slot, 20)
        unit = "unit" if body.slot in recipe_engine.UNIT_BASED_SLOTS else "g"
        db.add(models.RecipeIngredient(recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=qty, unit=unit, slot=body.slot))
    db.commit()
    db.refresh(recipe)

    lines: list[RecipeIngredientLine] = []
    for ri in recipe.ingredients:
        active_price = next((p for p in ri.ingredient.prices if p.status == "ACTIVE"), None)
        lines.append(
            RecipeIngredientLine(
                ingredient_id=ri.ingredient_id, name=ri.ingredient.name, quantity=ri.quantity, unit=ri.unit,
                unit_price=active_price.price if active_price else None,
                price_status=active_price.status if active_price else "PRICE_MISSING",
            )
        )
    recipe.allergens = aggregate_allergens([ri.ingredient.allergens for ri in recipe.ingredients])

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

    # The recipe changed — any existing hero image no longer matches it.
    # Flag rather than delete, so the client can still see the old shot
    # while deciding whether to spend budget on a fresh one (brief
    # section 26 lifecycle: generated -> review -> ... -> regenerating).
    stale_assets = db.query(models.Asset).filter_by(menu_item_id=item.id, asset_type="food_packshot").all()
    for asset in stale_assets:
        asset.status = "regenerating"

    db.commit()

    return {
        "item_id": item.id,
        "selling_price": item.selling_price,
        "status": item.status,
        "recipe_cost": recipe.recipe_cost,
        "food_cost_ratio": recipe.food_cost_ratio,
        "food_cost_status": recipe.food_cost_status,
        "allergens": recipe.allergens,
        "version": recipe.version,
        "stale_images": len(stale_assets),
    }


@router.get("/{project_id}/packaging-style-options")
def get_packaging_style_options(project_id: str, db: Session = Depends(get_db)):
    """Click-only packaging presentation choices for products/sides (never
    drinks — they're pre-packaged cans/bottles, no styling choice to make)."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return {"options": packaging_engine.get_packaging_style_catalog()}


@router.get("/{project_id}/builder/categories")
def get_builder_categories(project_id: str, db: Session = Depends(get_db)):
    """'Game mode' data source: every click-only category (protéines, base,
    croustillant, sauces, toppings, packaging, thème, sides, boissons,
    desserts) in one payload, each option carrying a short client-facing
    caption and — where the curated library actually has one — a reference
    photo. No live web search (explicit user decision, 2026-08-25): this is
    a free, hand-curated library, not a paid search API call per click."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return {"categories": reference_library.get_builder_categories(project.food_category)}


@router.patch("/{project_id}/menu-items/{item_id}/packaging")
def set_item_packaging_style(project_id: str, item_id: str, body: schemas.PackagingChoiceIn, db: Session = Depends(get_db)):
    item = db.get(models.MenuItem, item_id)
    if not item or item.category.project_id != project_id:
        raise HTTPException(404, "Menu item not found")
    if item.category.name == "drinks":
        raise HTTPException(400, "Drinks don't have a packaging style — they're sold as-is.")
    if not packaging_engine.is_packaging_style_valid_for_category(body.packaging_style, item.category.name):
        raise HTTPException(422, f"'{body.packaging_style}' is not a valid packaging style for category '{item.category.name}'")

    item.packaging_style = body.packaging_style
    # The photo will now show different packaging — flag any existing hero
    # image as stale rather than deleting it (same pattern as recipe swaps).
    stale_assets = db.query(models.Asset).filter_by(menu_item_id=item.id, asset_type="food_packshot").all()
    for asset in stale_assets:
        asset.status = "regenerating"
    db.commit()
    return {"item_id": item.id, "packaging_style": item.packaging_style, "stale_images": len(stale_assets)}


@router.get("/{project_id}/theme-options")
def get_theme_options(project_id: str, db: Session = Depends(get_db)):
    """The refinement funnel — every step is a dropdown of real choices,
    never free text, so the client can dial in exactly the mood/angle/
    background/styling/light they want before any image is generated."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return {"funnel": visual_intelligence.get_theme_funnel_catalog()}


@router.post("/{project_id}/theme")
def set_theme_selection(project_id: str, body: schemas.ThemeSelectionIn, db: Session = Depends(get_db)):
    """Locks the client's theme funnel choices onto the project's Visual
    DNA — every future generation (bowls, sides, desserts, marketplace,
    logo...) uses it automatically, not just the next single image."""
    dna = db.query(models.VisualDNA).filter_by(project_id=project_id).order_by(models.VisualDNA.created_at.desc()).first()
    if not dna:
        raise HTTPException(400, "No Visual DNA locked yet — select a creative direction first.")

    selections = {k: v for k, v in body.model_dump().items() if v}
    fragment = visual_intelligence.build_theme_prompt_fragment(selections)

    style_lock = dict(dna.style_lock)
    style_lock["theme_selections"] = selections
    style_lock["theme_prompt_fragment"] = fragment
    dna.style_lock = style_lock

    # Existing hero images no longer reflect the newly-dialed-in theme.
    stale_assets = db.query(models.Asset).filter_by(project_id=project_id, asset_type="food_packshot").all()
    for asset in stale_assets:
        asset.status = "regenerating"
    db.commit()

    return {"theme_selections": selections, "theme_prompt_fragment": fragment, "stale_images": len(stale_assets)}


@router.patch("/{project_id}/spend-cap")
def set_spend_cap(project_id: str, body: schemas.SpendCapIn, db: Session = Depends(get_db)):
    """Explicit, one-off per-project override of the AI spend cap — never
    changes the global default other projects/future concepts inherit."""
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    project.spend_cap_usd = body.spend_cap_usd
    db.commit()
    return {"project_id": project.id, "spend_cap_usd": project.spend_cap_usd}
