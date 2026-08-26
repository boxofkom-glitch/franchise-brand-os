import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app import models
from app.engines.asset_engine import BudgetExceededError, assert_within_budget, get_project_spend_cap_usd, log_ai_generation


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_project_without_override_uses_global_default(db_session):
    project = models.Project(name="Test", food_category="asian_street_food", ambiance="test")
    db_session.add(project)
    db_session.commit()
    assert get_project_spend_cap_usd(db_session, project.id) == 1.00


def test_project_with_override_uses_its_own_cap(db_session):
    project = models.Project(name="Test", food_category="asian_street_food", ambiance="test", spend_cap_usd=2.50)
    db_session.add(project)
    db_session.commit()
    assert get_project_spend_cap_usd(db_session, project.id) == 2.50


def test_default_cap_still_blocks_at_1_dollar_without_override(db_session):
    project = models.Project(name="Test", food_category="asian_street_food", ambiance="test")
    db_session.add(project)
    db_session.commit()
    log_ai_generation(db_session, project.id, "openai", "gpt-image-1", "image", 0.90)

    with pytest.raises(BudgetExceededError):
        assert_within_budget(db_session, project.id, 0.19)  # 1.09 > default 1.00 cap


def test_raised_cap_actually_permits_the_higher_spend(db_session):
    project = models.Project(name="Test", food_category="asian_street_food", ambiance="test", spend_cap_usd=2.50)
    db_session.add(project)
    db_session.commit()
    log_ai_generation(db_session, project.id, "openai", "gpt-image-1", "image", 0.90)

    assert_within_budget(db_session, project.id, 0.19)  # 1.09 <= 2.50, should not raise


def test_raising_one_project_cap_does_not_affect_others(db_session):
    p1 = models.Project(name="P1", food_category="asian_street_food", ambiance="test", spend_cap_usd=2.50)
    p2 = models.Project(name="P2", food_category="asian_street_food", ambiance="test")
    db_session.add_all([p1, p2])
    db_session.commit()

    assert get_project_spend_cap_usd(db_session, p1.id) == 2.50
    assert get_project_spend_cap_usd(db_session, p2.id) == 1.00
