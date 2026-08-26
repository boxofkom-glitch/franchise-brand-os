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


def test_component_options_endpoint_returns_pickable_choices(client):
    test_client, project_id = client
    resp = test_client.get(f"/api/projects/{project_id}/component-options")
    assert resp.status_code == 200
    data = resp.json()
    assert "proteins" in data["category_library"]
    assert "sides" in data["universal_catalogs"]
    assert any(o["component_key"] == "coca_cola_33cl" for o in data["universal_catalogs"]["drinks"])
    assert "desserts" in data["universal_catalogs"]


def test_swap_recipe_component_updates_cost_without_free_text(client):
    test_client, project_id = client
    menu_resp = test_client.get(f"/api/projects/{project_id}/menu")
    original_item = next(
        item for cat in menu_resp.json() if cat["category"] == "bowls" for item in cat["items"] if item["name"] == "The Original"
    )
    original_ratio = original_item["recipe"]["food_cost_ratio"]
    protein_line = next(i for i in original_item["recipe"]["ingredients"] if i["slot"] == "proteins")
    assert protein_line["ingredient_name"] == "tenders"

    swap_resp = test_client.patch(
        f"/api/projects/{project_id}/menu-items/{original_item['id']}/recipe",
        json={"slot": "proteins", "component_key": "cordon_bleu"},
    )
    assert swap_resp.status_code == 200
    data = swap_resp.json()
    assert data["food_cost_status"] in ("OK", "WARN", "REJECT") and data["food_cost_status"] != "UNCOMPUTED"
    assert data["version"] == 2

    menu_resp_2 = test_client.get(f"/api/projects/{project_id}/menu")
    updated_item = next(
        item for cat in menu_resp_2.json() if cat["category"] == "bowls" for item in cat["items"] if item["name"] == "The Original"
    )
    updated_protein = next(i for i in updated_item["recipe"]["ingredients"] if i["slot"] == "proteins")
    assert updated_protein["ingredient_name"] == "cordon_bleu"
    # cordon_bleu is pricier than tenders -> ratio should move, proving
    # cost_engine (not the client, not an LLM) recomputed it.
    assert updated_item["recipe"]["food_cost_ratio"] != original_ratio


def test_swap_never_leaves_a_rejected_recipe_marked_approved(client):
    test_client, project_id = client
    menu_resp = test_client.get(f"/api/projects/{project_id}/menu")
    item = next(
        item for cat in menu_resp.json() if cat["category"] == "bowls" for item in cat["items"] if item["name"] == "Crispy Veggie"
    )
    # swap tofu -> cordon_bleu (pricier) — likely raises cost
    swap_resp = test_client.patch(
        f"/api/projects/{project_id}/menu-items/{item['id']}/recipe",
        json={"slot": "proteins", "component_key": "cordon_bleu"},
    )
    assert swap_resp.status_code == 200
    data = swap_resp.json()
    if data["food_cost_status"] == "REJECT":
        assert data["status"] != "approved"
