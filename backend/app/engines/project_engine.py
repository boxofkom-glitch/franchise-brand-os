"""Project engine: the central orchestrator (brief section 8, 45).

Runs BRIEF -> CONCEPT -> MARKET RESEARCH -> 3 DIRECTIONS -> VISUAL DNA ->
BRAND -> MENU -> RECIPES -> COST -> (optional) IMAGE for one hero item,
persisting a WorkflowRun row per step so the dashboard can show real
progress/errors instead of an opaque "generating...".

Every step here either calls a deterministic engine directly, or calls an
AI-backed engine that itself falls back to deterministic output when no
OPENAI_API_KEY is configured — so the whole pipeline can run, and be
tested, with zero external API calls.
"""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app import models
from app.engines import (
    asset_engine,
    brand_engine,
    compliance_engine,
    concept_engine,
    finance_engine,
    market_intelligence,
    menu_engine,
    operations_engine,
    packaging_engine,
    recipe_engine,
    visual_intelligence,
)
from app.engines.cost_engine import RecipeIngredientLine, evaluate_food_cost
from app.engines.pricing_seed import SEED_PRICES_EUR_PER_G
from app.providers.ai import TextGenerationProvider
from app.providers.ai.openai_provider import TEXT_GENERATION_COST_ESTIMATE_USD
from app.providers.search import NullSearchProvider

DEMO_PRICE_INCL_TAX_BY_CATEGORY = {
    "bowls": 10.90,
    "sides": 5.90,
    "desserts": 4.90,
    "drinks": 2.90,
}


def _log_step(db: Session, project: models.Project, step: str, status: str, detail: dict | None = None) -> None:
    run = models.WorkflowRun(project_id=project.id, step=step, status=status, detail=detail or {})
    db.add(run)
    progress = dict(project.progress or {})
    progress[step] = status
    project.progress = progress
    db.commit()


def run_full_pipeline(
    db: Session,
    project: models.Project,
    text_provider: TextGenerationProvider | None,
) -> models.Project:
    _run_concept_and_market(db, project, text_provider)
    directions = _run_visual_directions(db, project, text_provider)
    dna = _run_visual_dna(db, project, directions)
    _run_brand(db, project, dna, text_provider)
    _run_menu_and_recipes(db, project)
    _run_packaging(db, project)
    _run_operations(db, project)
    _run_legal(db, project)
    _run_finance(db, project)
    _log_step(db, project, "pipeline", "completed")
    return project


def _run_packaging(db: Session, project: models.Project) -> None:
    _log_step(db, project, "packaging", "running")
    recs = packaging_engine.recommend_packaging(project.food_category)
    for r in recs:
        db.add(
            models.Packaging(
                project_id=project.id,
                item_type=r.item_type,
                material=r.material,
                recommendation_reason=r.reason,
                cost_estimate=r.cost_estimate,
                status="generated",
            )
        )
    db.commit()
    _log_step(db, project, "packaging", "completed", {"items": len(recs)})


def _run_operations(db: Session, project: models.Project) -> None:
    _log_step(db, project, "operations", "running")
    recipes = (
        db.query(models.Recipe)
        .join(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project.id)
        .all()
    )
    recipe_dicts = [
        {
            "id": r.id,
            "menu_item_name": r.menu_item.name,
            "procedure_steps": r.procedure.split("\n") if r.procedure else [],
            "allergens": r.allergens,
        }
        for r in recipes
    ]
    manual = operations_engine.build_full_manual(recipe_dicts)
    for proc in manual:
        db.add(
            models.Procedure(
                project_id=project.id,
                section=proc.section,
                title=proc.title,
                steps=proc.steps,
                source_recipe_ids=proc.source_recipe_ids,
                status="generated",
            )
        )
    db.commit()
    _log_step(db, project, "operations", "completed", {"procedures": len(manual)})


def _run_legal(db: Session, project: models.Project) -> None:
    _log_step(db, project, "legal", "running")
    ensure_legal_rules_seeded(db)
    rules = db.query(models.LegalRule).filter_by(country=project.country).all()
    rule_dicts = [{"rule_code": r.rule_code, "description": r.description, "applicability": r.applicability, "source": r.source} for r in rules]
    context = {"sells_meat": True, "sells_alcohol": False, "delivery": True}  # derived from category/brief defaults
    applicable = compliance_engine.determine_applicable_rules(rule_dicts, context)
    for rule in applicable:
        stub = compliance_engine.generate_legal_document_stub(rule)
        db.add(
            models.LegalDocument(
                project_id=project.id,
                rule_code=stub["rule_code"],
                title=stub["title"],
                content=stub["content"],
                status=stub["status"],
            )
        )
    db.commit()
    _log_step(db, project, "legal", "completed", {"applicable_documents": len(applicable)})


def ensure_legal_rules_seeded(db: Session) -> None:
    existing_codes = {r.rule_code for r in db.query(models.LegalRule).all()}
    for seed in compliance_engine.DEFAULT_FR_RULES:
        if seed.rule_code in existing_codes:
            continue
        db.add(
            models.LegalRule(
                country=seed.country,
                rule_code=seed.rule_code,
                description=seed.description,
                applicability=seed.applicability,
                source=seed.source,
                effective_date=seed.effective_date,
                version=seed.version,
            )
        )
    db.commit()


def _run_finance(db: Session, project: models.Project) -> None:
    _log_step(db, project, "finance", "running")
    recipes = (
        db.query(models.Recipe)
        .join(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project.id)
        .all()
    )
    computed_ratios = [r.food_cost_ratio for r in recipes if r.food_cost_status != "UNCOMPUTED"]
    avg_food_cost_ratio = sum(computed_ratios) / len(computed_ratios) if computed_ratios else 0.28

    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project.id)
        .all()
    )
    avg_ticket = sum(i.selling_price for i in menu_items) / len(menu_items) if menu_items else 8.0

    packaging_items = db.query(models.Packaging).filter_by(project_id=project.id).all()
    packaging_cost = round(sum(p.cost_estimate for p in packaging_items), 4)

    assumptions = finance_engine.FinanceAssumptions(
        avg_ticket_eur=round(avg_ticket, 2),
        food_cost_ratio=round(avg_food_cost_ratio, 4),
        packaging_cost_per_order_eur=packaging_cost,
    )
    scenarios = finance_engine.build_scenarios(assumptions)

    for name, result in scenarios.items():
        db.add(
            models.FinancialModel(
                project_id=project.id,
                scenario=name,
                assumptions={
                    "avg_ticket_eur": assumptions.avg_ticket_eur,
                    "food_cost_ratio": assumptions.food_cost_ratio,
                    "packaging_cost_per_order_eur": assumptions.packaging_cost_per_order_eur,
                    "label": result["assumption_label"],
                },
                results={"year_revenue": result["year_revenue"], "year_ebitda": result["year_ebitda"], "year_ebitda_margin": result["year_ebitda_margin"]},
            )
        )
    db.commit()
    _log_step(db, project, "finance", "completed", {"scenarios": list(scenarios.keys())})


def _try_text_provider(db: Session, project: models.Project, text_provider: TextGenerationProvider | None) -> TextGenerationProvider | None:
    """Every text call must clear the SAME per-project budget ledger as
    image calls (brief section 50 / explicit user instruction after the
    1€ cap broke on 2026-08-24 — text calls were previously uncapped
    entirely). Degrades gracefully to the deterministic fallback rather
    than crashing the pipeline when the budget is exhausted."""
    if text_provider is None:
        return None
    try:
        asset_engine.assert_within_budget(db, project.id, TEXT_GENERATION_COST_ESTIMATE_USD)
    except asset_engine.BudgetExceededError as exc:
        _log_step(db, project, "ai_budget", "blocked", {"reason": str(exc)})
        return None
    return text_provider


def _run_concept_and_market(db: Session, project: models.Project, text_provider: TextGenerationProvider | None) -> None:
    text_provider = _try_text_provider(db, project, text_provider)

    _log_step(db, project, "market_research", "running")
    report = market_intelligence.run_market_research(
        project.food_category, project.name, NullSearchProvider(), text_provider
    )
    _log_step(db, project, "market_research", "completed", {"confidence": report.confidence, "queries": report.queries_used})

    _log_step(db, project, "concept", "running")
    try:
        concept_result = concept_engine.generate_concept(project.name, project.food_category, project.ambiance, text_provider)
        if text_provider is not None:
            asset_engine.log_ai_generation(db, project.id, "openai", text_provider.model, "text", TEXT_GENERATION_COST_ESTIMATE_USD)
    except Exception as exc:  # noqa: BLE001 - any provider failure (quota, network...) degrades to the fallback, never crashes the pipeline
        _log_step(db, project, "ai_provider_error", "failed", {"step": "concept", "error": str(exc)})
        concept_result = concept_engine.generate_concept(project.name, project.food_category, project.ambiance, None)
    concept = models.Concept(
        project_id=project.id,
        positioning=concept_result.positioning,
        target_audience=concept_result.target_audience,
        promise=concept_result.promise,
        differentiation=concept_result.differentiation,
        brand_tone=concept_result.brand_tone,
        range_architecture=concept_result.range_architecture,
        market_research={
            "confidence": report.confidence,
            "queries_used": report.queries_used,
            "dominant_trends": report.dominant_trends,
            "emerging_trends": report.emerging_trends,
            "avoid": report.avoid,
            "generated_at": report.generated_at,
        },
        status="generated",
    )
    db.add(concept)
    db.commit()
    _log_step(db, project, "concept", "completed", {"concept_id": concept.id})


def _run_visual_directions(db: Session, project: models.Project, text_provider) -> list[models.VisualDirection]:
    _log_step(db, project, "visual_directions", "running")
    profile = visual_intelligence.get_visual_profile(project.food_category)

    preset_directions = [
        {
            "code": "A",
            "name": "Urban Raw",
            "description": "Textures industrielles, matériaux bruts, photographie mono haute contraste avec une couleur accent.",
            "palette": {"primary": "#111111", "accent": "#C7F000", "neutral": "#F5EFE2"},
            "typography": {"display": "condensed bold grotesk", "body": "grotesk regular"},
            "photography": {
                "camera": "45_degree_overhead", "lighting": "hard_directional",
                "color_treatment": "high_contrast_mono_plus_accent",
                "background": "polished dark concrete surface, softly blurred industrial studio backdrop",
            },
            "scores": (88, 90, 92, 85, 80),
        },
        {
            "code": "B",
            "name": "Asian Editorial",
            "description": "Photographie culinaire éditoriale épurée, respiration généreuse, pairing serif/sans raffiné, minimalisme premium.",
            "palette": {"primary": "#F5EFE2", "accent": "#593D2B", "neutral": "#111111"},
            "typography": {"display": "modern serif", "body": "humanist sans"},
            "photography": {
                "camera": "top_down", "lighting": "soft_studio_directional", "color_treatment": "natural_warm",
                "background": "warm light wood table surface, softly blurred neutral backdrop",
            },
            "scores": (82, 84, 88, 78, 92),
        },
        {
            "code": "C",
            "name": "Neon Street",
            "description": "Énergie night-market, noir profond et fuchsia saturé, touches de rouge, typographie display forte, grain tactile marqué.",
            # Verbatim from the user's master art-direction brief for this
            # brand ("Prompt Maître — Direction Artistique Crousty"):
            # deep black + off-white + fuchsia/magenta + red touches —
            # never orange/pastel/corporate.
            "palette": {"primary": "#0A0A0A", "accent": "#FF2E9F", "secondary": "#E8232F", "neutral": "#F7F3EC"},
            "typography": {
                "display": "bold condensed display with a thick contrasting outline stroke (comic/street style)",
                "body": "grotesk regular",
                "accent_word": "a contrasting cursive/script face for a secondary word or tagline, paired against the bold display",
            },
            "photography": {
                "camera": "45_degree_overhead", "lighting": "colored_directional", "color_treatment": "saturated_night",
                "background": (
                    "dark surface with a subtle saturated ambient glow, layered with a flat vector-line "
                    "illustration of a city skyline silhouette in a single accent color low in the frame, "
                    "plus loose hand-painted brush/paint-splash accents in white or the accent color at the "
                    "edges — this exact illustrated backdrop (skyline + splash accents) is reused identically "
                    "on every product photo for the brand, never redrawn differently per item"
                ),
            },
            "scores": (90, 93, 90, 91, 75),
        },
    ]

    directions: list[models.VisualDirection] = []
    for preset in preset_directions:
        score = visual_intelligence.score_direction(*preset["scores"])
        direction = models.VisualDirection(
            project_id=project.id,
            code=preset["code"],
            name=preset["name"],
            description=preset["description"],
            palette=preset["palette"],
            typography=preset["typography"],
            photography=preset["photography"],
            trend_score={
                "relevance": score.relevance,
                "modernity": score.modernity,
                "category_fit": score.category_fit,
                "distinctiveness": score.distinctiveness,
                "premium_perception": score.premium_perception,
                "average": score.average,
            },
            status="generated",
        )
        db.add(direction)
        directions.append(direction)
    db.commit()

    # Auto-select the highest-scoring direction for the demo pipeline; a
    # human can re-select via the API before locking Visual DNA (brief
    # section 42/43 — nothing here is final just because it was generated).
    best = max(directions, key=lambda d: d.trend_score["average"])
    best.selected = True
    db.commit()

    _log_step(
        db, project, "visual_directions", "completed",
        {"directions": [d.code for d in directions], "auto_selected": best.code, "category_avoid": profile.get("avoid", [])},
    )
    return directions


def _run_visual_dna(db: Session, project: models.Project, directions: list[models.VisualDirection]) -> models.VisualDNA:
    _log_step(db, project, "visual_dna", "running")
    selected = next((d for d in directions if d.selected), directions[0])

    class _DirLike:
        pass

    direction_obj = visual_intelligence.CreativeDirection(
        code=selected.code,
        name=selected.name,
        description=selected.description,
        palette=selected.palette,
        typography=selected.typography,
        photography=selected.photography,
        trend_score=visual_intelligence.TrendScore(**{k: v for k, v in selected.trend_score.items() if k != "average"}),
    )
    style_lock = visual_intelligence.build_style_lock(direction_obj)

    dna = models.VisualDNA(
        project_id=project.id,
        source_direction_id=selected.id,
        status="approved",
        style_lock=style_lock,
        data={
            "palette": selected.palette,
            "typography": selected.typography,
            "photography": selected.photography,
            "marketplace_profile": visual_intelligence.MARKETPLACE_VISUAL_PROFILE,
        },
    )
    db.add(dna)
    db.commit()
    _log_step(db, project, "visual_dna", "completed", {"visual_dna_id": dna.id, "source_direction": selected.code})
    return dna


def _run_brand(db: Session, project: models.Project, dna: models.VisualDNA, text_provider) -> None:
    _log_step(db, project, "brand", "running")
    text_provider = _try_text_provider(db, project, text_provider)
    concept = db.query(models.Concept).filter_by(project_id=project.id).order_by(models.Concept.version.desc()).first()
    positioning = concept.positioning if concept else ""
    try:
        guideline = brand_engine.generate_brand_guideline(project.name, positioning, dna.data, text_provider)
        if text_provider is not None:
            asset_engine.log_ai_generation(db, project.id, "openai", text_provider.model, "text", TEXT_GENERATION_COST_ESTIMATE_USD)
    except Exception as exc:  # noqa: BLE001 - any provider failure degrades to the fallback, never crashes the endpoint
        _log_step(db, project, "ai_provider_error", "failed", {"step": "brand", "error": str(exc)})
        guideline = brand_engine.generate_brand_guideline(project.name, positioning, dna.data, None)
    brand = models.BrandVersion(
        project_id=project.id,
        version="1.0",
        status="draft",
        logo_concept=guideline.logo_concept,
        naming_rationale=guideline.naming_rationale,
        voice_and_tone=guideline.voice_and_tone,
        guidelines=guideline.guidelines,
    )
    db.add(brand)
    db.commit()
    _log_step(db, project, "brand", "completed", {"brand_version_id": brand.id})


def _get_or_create_ingredient(db: Session, component_key: str) -> models.Ingredient:
    ingredient = db.query(models.Ingredient).filter_by(name=component_key).first()
    if ingredient:
        return ingredient
    ingredient = models.Ingredient(name=component_key, unit="g", allergens=recipe_engine.ALLERGEN_MAP.get(component_key, []))
    db.add(ingredient)
    db.flush()

    price_eur = SEED_PRICES_EUR_PER_G.get(component_key)
    price_row = models.IngredientPrice(
        ingredient_id=ingredient.id,
        supplier_id=None,
        price=price_eur if price_eur is not None else 0.0,
        unit="g",
        source="seed_estimate" if price_eur is not None else "PRICE_MISSING",
        status="ACTIVE" if price_eur is not None else "PRICE_MISSING",
        observed_at=datetime.now(timezone.utc),
    )
    db.add(price_row)
    db.commit()
    return ingredient


def _run_menu_and_recipes(db: Session, project: models.Project) -> None:
    _log_step(db, project, "menu", "running")

    # Only the concept-specific hero dishes (e.g. the 6 crousty bowls) are
    # auto-created here. Sides/drinks/desserts are deliberately NOT
    # auto-picked — the client chooses them from the real catalog via
    # /menu/customize-extras (explicit user instruction: don't decide for
    # them). Other categories don't have an authored hero-dish preset yet
    # (see menu_engine module note: each new concept needs the same
    # real-market verification pass "riz crousty" got before shipping one).
    specs = menu_engine.urban_crousty_bowl_specs() if project.food_category == "asian_street_food" else []

    categories: dict[str, models.MenuCategory] = {}
    rejected_items = []

    for spec in specs:
        if spec.category not in categories:
            cat = models.MenuCategory(project_id=project.id, name=spec.category, sort_order=len(categories))
            db.add(cat)
            db.flush()
            categories[spec.category] = cat

        price_incl_tax = DEMO_PRICE_INCL_TAX_BY_CATEGORY.get(spec.category, 5.0)
        menu_item = models.MenuItem(
            category_id=categories[spec.category].id,
            name=spec.name,
            description=spec.description_hint,
            selling_price=price_incl_tax,
            tax_rate=0.10,
            status="draft",
        )
        db.add(menu_item)
        db.flush()

        draft = recipe_engine.build_recipe_draft(spec)
        recipe = models.Recipe(
            menu_item_id=menu_item.id,
            yield_portions=draft.yield_portions,
            procedure="\n".join(draft.procedure_steps),
            allergens=draft.allergens,
            status="draft",
        )
        db.add(recipe)
        db.flush()

        lines_for_costing: list[RecipeIngredientLine] = []
        for line in draft.lines:
            ingredient = _get_or_create_ingredient(db, line.component_key)
            active_price = next((p for p in ingredient.prices if p.status == "ACTIVE"), None)
            ri = models.RecipeIngredient(
                recipe_id=recipe.id, ingredient_id=ingredient.id, quantity=line.quantity, unit=line.unit, slot=line.slot
            )
            db.add(ri)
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

        evaluation = evaluate_food_cost(lines_for_costing, price_incl_tax, tax_rate=0.10)

        if evaluation.status.value == "REJECT":
            # Brief section 30: the engine must ATTEMPT automatic correction
            # before just flagging a rejection. Of the listed levers
            # (grammage / component swap / ingredient / supplier / price),
            # only "raise selling price" is safe to apply automatically here
            # — the others are menu/recipe design decisions for a human
            # chef. The corrected price is applied but the item is left at
            # status "review", never "approved", so a human still confirms
            # the price change before publishing (brief section 43).
            price_lever = next((s for s in evaluation.suggestions if s["lever"] == "increase_selling_price"), None)
            original_price = price_incl_tax
            original_ratio = evaluation.ratio
            if price_lever:
                price_incl_tax = price_lever["required_selling_price_incl_tax"]
                menu_item.selling_price = price_incl_tax
                evaluation = evaluate_food_cost(lines_for_costing, price_incl_tax, tax_rate=0.10)
                recipe.recipe_cost = evaluation.recipe_cost
                recipe.food_cost_ratio = evaluation.ratio
                recipe.food_cost_status = evaluation.status.value
                rejected_items.append(
                    {
                        "item": menu_item.name,
                        "original_ratio": original_ratio,
                        "auto_corrected": True,
                        "lever_applied": "increase_selling_price",
                        "original_price_incl_tax": original_price,
                        "corrected_price_incl_tax": price_incl_tax,
                        "new_ratio": evaluation.ratio,
                        "new_status": evaluation.status.value,
                    }
                )
                menu_item.status = "review"
            else:
                recipe.recipe_cost = evaluation.recipe_cost
                recipe.food_cost_ratio = evaluation.ratio
                recipe.food_cost_status = evaluation.status.value
                rejected_items.append({"item": menu_item.name, "ratio": evaluation.ratio, "suggestions": evaluation.suggestions})
                menu_item.status = "needs_review"
        else:
            recipe.recipe_cost = evaluation.recipe_cost
            recipe.food_cost_ratio = evaluation.ratio
            recipe.food_cost_status = evaluation.status.value
            menu_item.status = "approved" if evaluation.status.value == "OK" else "review"
        db.commit()

    still_blocked = [r for r in rejected_items if not r.get("auto_corrected")]
    auto_corrected = [r for r in rejected_items if r.get("auto_corrected")]

    _log_step(
        db, project, "menu", "completed",
        {"items_created": sum(len(list(c.items)) for c in categories.values()) if categories else 0, "rejected_food_cost": rejected_items},
    )
    _log_step(db, project, "recipes", "completed", {"rejected_food_cost": rejected_items})
    _log_step(
        db, project, "costing", "completed" if not still_blocked else "blocked",
        {"still_blocked": still_blocked, "auto_corrected": auto_corrected},
    )
