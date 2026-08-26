import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app import models
from app.engines import project_engine


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    seed_db = TestSession()
    project = models.Project(name="Test Brand", food_category="asian_street_food", ambiance="test")
    seed_db.add(project)
    seed_db.commit()
    project_engine.run_full_pipeline(seed_db, project, text_provider=None)
    project_id = project.id
    seed_db.close()

    with TestClient(app) as test_client:
        yield test_client, project_id

    app.dependency_overrides.clear()


def test_customize_extras_creates_chosen_sides_and_drinks(client):
    test_client, project_id = client
    resp = test_client.post(
        f"/api/projects/{project_id}/menu/customize-extras",
        json={"sides": ["nems_x4", "tenders_x4"], "drinks": ["coca_cola_33cl"], "desserts": ["mochi_duo"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert set(data["added"]) == {"Nems (x4)", "Tenders (x4)", "Coca-Cola 33cl", "Mochi Duo"}

    menu = test_client.get(f"/api/projects/{project_id}/menu").json()
    sides = next(c for c in menu if c["category"] == "sides")["items"]
    assert {i["name"] for i in sides} == {"Nems (x4)", "Tenders (x4)"}


def test_customize_extras_rerun_keeps_matching_items_and_removes_unchecked(client):
    """Regression guard: a previous bug matched existing items by their
    FIRST recipe ingredient regardless of slot, which corrupted multi-
    component catalog items (e.g. a dessert with both a crunch AND a
    unit_item component) — matching must use the unit_item slot only."""
    test_client, project_id = client
    test_client.post(
        f"/api/projects/{project_id}/menu/customize-extras",
        json={"sides": ["nems_x4"], "drinks": [], "desserts": ["mochi_duo"]},
    )

    # Second call with the same selection must be a no-op (all "kept"),
    # never delete-and-recreate, and never rename/duplicate.
    resp = test_client.post(
        f"/api/projects/{project_id}/menu/customize-extras",
        json={"sides": ["nems_x4"], "drinks": [], "desserts": ["mochi_duo"]},
    )
    data = resp.json()
    assert data["added"] == []
    assert set(data["kept"]) == {"Nems (x4)", "Mochi Duo"}
    assert data["removed"] == []

    menu = test_client.get(f"/api/projects/{project_id}/menu").json()
    sides = next(c for c in menu if c["category"] == "sides")["items"]
    desserts = next(c for c in menu if c["category"] == "desserts")["items"]
    assert len(sides) == 1
    assert len(desserts) == 1
    assert desserts[0]["name"] == "Mochi Duo"


def test_customize_extras_removes_unchecked_items(client):
    test_client, project_id = client
    test_client.post(
        f"/api/projects/{project_id}/menu/customize-extras",
        json={"sides": ["nems_x4", "tenders_x4"], "drinks": [], "desserts": []},
    )
    resp = test_client.post(
        f"/api/projects/{project_id}/menu/customize-extras",
        json={"sides": ["nems_x4"], "drinks": [], "desserts": []},
    )
    assert resp.json()["removed"] == ["Tenders (x4)"]
