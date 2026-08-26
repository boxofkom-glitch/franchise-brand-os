import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app import models
from app.engines import project_engine


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_full_pipeline_runs_end_to_end_without_openai_key(db_session):
    """The whole BRIEF->...->COSTING pipeline must run with a deterministic
    fallback when no OPENAI_API_KEY is configured (brief section 55/56:
    the system should not be blocked by a missing external dependency)."""
    project = models.Project(
        name="Urban Crousty",
        food_category="asian_street_food",
        ambiance="urban, bold, tactile, premium accessible",
        palette_choice="",
    )
    db_session.add(project)
    db_session.commit()

    project_engine.run_full_pipeline(db_session, project, text_provider=None)

    assert project.progress.get("pipeline") == "completed"

    concept = db_session.query(models.Concept).filter_by(project_id=project.id).first()
    assert concept is not None
    assert concept.positioning

    directions = db_session.query(models.VisualDirection).filter_by(project_id=project.id).all()
    assert len(directions) == 3
    assert sum(1 for d in directions if d.selected) == 1

    dna = db_session.query(models.VisualDNA).filter_by(project_id=project.id).first()
    assert dna is not None
    assert dna.style_lock.get("camera")

    brand = db_session.query(models.BrandVersion).filter_by(project_id=project.id).first()
    assert brand is not None
    assert brand.logo_concept

    menu_items = db_session.query(models.MenuItem).all()
    # Only the 6 hero bowls are auto-created; sides/drinks/desserts are
    # client-chosen afterward via /menu/customize-extras, not auto-picked.
    assert len(menu_items) == 6

    recipes = db_session.query(models.Recipe).all()
    assert len(recipes) == 6
    for recipe in recipes:
        assert recipe.food_cost_status in ("OK", "WARN", "REJECT")


def test_no_recipe_with_reject_status_is_marked_approved(db_session):
    """Regression guard for the single most important business rule: a
    REJECTed food-cost recipe's menu item must never end up 'approved'."""
    project = models.Project(name="Test Brand", food_category="asian_street_food", ambiance="test")
    db_session.add(project)
    db_session.commit()

    project_engine.run_full_pipeline(db_session, project, text_provider=None)

    menu_items = db_session.query(models.MenuItem).all()
    for item in menu_items:
        recipe = item.recipe
        if recipe and recipe.food_cost_status == "REJECT":
            assert item.status != "approved"


def test_rejected_recipes_are_auto_corrected_via_price_lever_not_silently_masked(db_session, monkeypatch):
    """Brief section 30: the engine must ATTEMPT automatic correction
    (here: raise selling price) rather than just flagging a REJECT and
    stopping. The corrected item must land within the food cost ceiling but
    stay at status 'review' (never 'approved') until a human confirms the
    new price — brief section 43.

    Forces a rejection deterministically (rather than relying on the demo
    menu happening to be tight) by making chicken artificially expensive."""
    from app.engines import pricing_seed

    for protein in ("tenders", "nuggets", "cordon_bleu", "fish_pane"):
        monkeypatch.setitem(pricing_seed.SEED_PRICES_EUR_PER_G, protein, 0.20)  # ~10-20x normal

    project = models.Project(name="Urban Crousty", food_category="asian_street_food", ambiance="test")
    db_session.add(project)
    db_session.commit()

    project_engine.run_full_pipeline(db_session, project, text_provider=None)

    costing_run = (
        db_session.query(models.WorkflowRun)
        .filter_by(project_id=project.id, step="menu")
        .order_by(models.WorkflowRun.created_at.desc())
        .first()
    )
    corrected = [r for r in costing_run.detail["rejected_food_cost"] if r.get("auto_corrected")]
    assert len(corrected) >= 1

    for entry in corrected:
        assert entry["new_ratio"] <= 0.30
        assert entry["corrected_price_incl_tax"] > entry["original_price_incl_tax"]
        menu_item = db_session.query(models.MenuItem).filter_by(name=entry["item"]).first()
        assert menu_item.status == "review"
        assert menu_item.recipe.food_cost_status in ("OK", "WARN")
