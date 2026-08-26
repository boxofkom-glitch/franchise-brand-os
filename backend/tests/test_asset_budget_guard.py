import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app import models
from app.engines.asset_engine import BudgetExceededError, assert_within_budget, get_project_spend_usd, log_ai_generation


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def make_project(db):
    project = models.Project(name="Test Brand", food_category="asian_street_food", ambiance="test")
    db.add(project)
    db.commit()
    return project


def test_spend_starts_at_zero(db_session):
    project = make_project(db_session)
    assert get_project_spend_usd(db_session, project.id) == 0.0


def test_assert_within_budget_passes_when_under_cap(db_session):
    project = make_project(db_session)
    assert_within_budget(db_session, project.id, 0.03)  # should not raise


def test_assert_within_budget_blocks_when_over_the_1_eur_equivalent_cap(db_session):
    """User-set hard rule: never exceed ~1 EUR of AI spend per project."""
    project = make_project(db_session)
    for _ in range(32):
        log_ai_generation(db_session, project.id, "openai", "gpt-image-1", "image", 0.03)
    assert get_project_spend_usd(db_session, project.id) == pytest.approx(0.96, abs=0.001)

    assert_within_budget(db_session, project.id, 0.04)  # 0.96 + 0.04 = 1.00, exactly at cap, allowed

    with pytest.raises(BudgetExceededError):
        assert_within_budget(db_session, project.id, 0.05)  # would push to 1.01, over cap


def test_budget_is_scoped_per_project():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    p1 = make_project(db)
    p2 = make_project(db)
    log_ai_generation(db, p1.id, "openai", "gpt-image-1", "image", 0.99)

    assert get_project_spend_usd(db, p1.id) == pytest.approx(0.99, abs=0.001)
    assert get_project_spend_usd(db, p2.id) == 0.0
    assert_within_budget(db, p2.id, 0.04)  # p1's near-exhausted budget must not affect p2


def test_deleting_an_asset_never_reduces_recorded_spend(db_session):
    """Regression guard for the exact bug that broke the 1€/project promise
    on 2026-08-24: the real OpenAI charge already happened at generation
    time. Deleting the Asset row (to clean up a stale/unwanted image) must
    NOT make the budget ledger think that money was never spent."""
    project = make_project(db_session)
    log_ai_generation(db_session, project.id, "openai", "gpt-image-1", "image", 0.03)
    asset = models.Asset(project_id=project.id, asset_type="food_packshot", cost_estimate_usd=0.03)
    db_session.add(asset)
    db_session.commit()

    spend_before = get_project_spend_usd(db_session, project.id)
    db_session.delete(asset)
    db_session.commit()
    spend_after = get_project_spend_usd(db_session, project.id)

    assert spend_after == spend_before == pytest.approx(0.03, abs=0.001)


def test_text_generation_calls_also_count_against_the_same_ledger(db_session):
    """Text calls (concept/brand) were previously uncapped entirely — the
    other half of the 2026-08-24 bug. They must share the exact same
    per-project ledger as image calls."""
    project = make_project(db_session)
    for _ in range(500):
        log_ai_generation(db_session, project.id, "openai", "gpt-4.1-mini", "text", 0.001)
    assert get_project_spend_usd(db_session, project.id) == pytest.approx(0.5, abs=0.001)

    log_ai_generation(db_session, project.id, "openai", "gpt-image-1", "image", 0.4)
    assert get_project_spend_usd(db_session, project.id) == pytest.approx(0.9, abs=0.001)

    with pytest.raises(BudgetExceededError):
        assert_within_budget(db_session, project.id, 0.2)  # 0.9 + 0.2 > 1.0
