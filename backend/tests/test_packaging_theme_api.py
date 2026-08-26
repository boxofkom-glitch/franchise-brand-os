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


def test_packaging_style_options_endpoint(client):
    test_client, project_id = client
    resp = test_client.get(f"/api/projects/{project_id}/packaging-style-options")
    assert resp.status_code == 200
    keys = {o["component_key"] for o in resp.json()["options"]}
    assert "kraft_tray_clear_lid" in keys


def test_set_packaging_style_on_a_bowl(client):
    test_client, project_id = client
    menu_resp = test_client.get(f"/api/projects/{project_id}/menu")
    item = next(item for cat in menu_resp.json() if cat["category"] == "bowls" for item in cat["items"])

    resp = test_client.patch(
        f"/api/projects/{project_id}/menu-items/{item['id']}/packaging",
        json={"packaging_style": "kraft_tray_clear_lid"},
    )
    assert resp.status_code == 200
    assert resp.json()["packaging_style"] == "kraft_tray_clear_lid"


def test_packaging_style_rejected_for_unknown_key(client):
    test_client, project_id = client
    menu_resp = test_client.get(f"/api/projects/{project_id}/menu")
    item = next(item for cat in menu_resp.json() if cat["category"] == "bowls" for item in cat["items"])

    resp = test_client.patch(
        f"/api/projects/{project_id}/menu-items/{item['id']}/packaging",
        json={"packaging_style": "not_a_real_style"},
    )
    assert resp.status_code == 422


def test_theme_options_endpoint_has_funnel(client):
    test_client, project_id = client
    resp = test_client.get(f"/api/projects/{project_id}/theme-options")
    assert resp.status_code == 200
    assert "ambiance" in resp.json()["funnel"]


def test_set_theme_selection_locks_it_onto_visual_dna(client):
    test_client, project_id = client
    resp = test_client.post(
        f"/api/projects/{project_id}/theme",
        json={"ambiance": "neon_night", "cadrage": "hero_45"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "neon" in data["theme_prompt_fragment"].lower()

    directions_resp = test_client.get(f"/api/projects/{project_id}/visual-directions")
    assert directions_resp.status_code == 200  # sanity: project still consistent
