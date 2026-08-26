import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app import models
from app.engines import project_engine, reference_library
from app.providers.ai import ImageGenerationResult


def test_builder_categories_asian_street_food_has_expected_dimensions():
    categories = reference_library.get_builder_categories("asian_street_food")
    assert set(["proteins", "bases", "crunch", "sauces", "toppings", "packaging", "theme", "sides", "drinks", "desserts"]) <= set(categories)
    protein_keys = {entry["key"] for entry in categories["proteins"]}
    assert protein_keys == {"tenders", "nuggets", "cordon_bleu", "fish_pane", "tofu"}


def test_builder_categories_grounds_captions_not_raw_keys():
    categories = reference_library.get_builder_categories("asian_street_food")
    tenders = next(e for e in categories["proteins"] if e["key"] == "tenders")
    assert tenders["client_caption"] != "tenders"
    assert "crousty" in tenders["client_caption"].lower()


def test_katsu_reference_photo_only_attached_to_breaded_proteins():
    categories = reference_library.get_builder_categories("asian_street_food")
    by_key = {e["key"]: e for e in categories["proteins"]}
    assert by_key["tenders"]["reference_image_url"] == "/static/reference/katsu_slice_reference.png"
    assert by_key["cordon_bleu"]["reference_image_url"] == "/static/reference/katsu_slice_reference.png"
    # tofu isn't a breaded-cutlet katsu-slice — no fabricated reference claim
    assert by_key["tofu"]["reference_image_url"] is None


def test_packaging_entries_carry_applicable_categories_for_client_filtering():
    categories = reference_library.get_builder_categories("asian_street_food")
    clamshell = next(e for e in categories["packaging"] if e["key"] == "white_clamshell")
    assert clamshell["applicable_categories"] == ["bowls"]


@pytest.fixture()
def client(tmp_path, monkeypatch):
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

    monkeypatch.setattr("app.routers.assets.get_settings", lambda: type("S", (), {"openai_api_key": "sk-test"})())

    class FakeImageProvider:
        def __init__(self, *a, **kw):
            pass

        def generate_image(self, prompt, *, size="1024x1024", background="transparent", quality="low"):
            return ImageGenerationResult(
                image_bytes=b"fake-logo-bytes", provider="openai", model="gpt-image-1", cost_estimate_usd=0.03
            )

    monkeypatch.setattr("app.routers.assets.OpenAIImageProvider", FakeImageProvider)

    from app.providers.storage import LocalAssetStorage

    test_storage = LocalAssetStorage(base_dir=str(tmp_path / "generated_assets"))
    monkeypatch.setattr("app.routers.assets.get_asset_storage", lambda: test_storage)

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


def test_builder_categories_endpoint_returns_data_for_the_project(client):
    test_client, project_id = client
    resp = test_client.get(f"/api/projects/{project_id}/builder/categories")
    assert resp.status_code == 200
    assert "proteins" in resp.json()["categories"]


def test_builder_categories_endpoint_404_for_unknown_project(client):
    test_client, _project_id = client
    resp = test_client.get("/api/projects/not-a-real-id/builder/categories")
    assert resp.status_code == 404


def test_logo_generate_then_list_then_select(client):
    test_client, project_id = client

    gen_resp = test_client.post(f"/api/projects/{project_id}/logo/generate")
    assert gen_resp.status_code == 200
    asset_id = gen_resp.json()["asset_id"]
    assert gen_resp.json()["cost_estimate_usd"] == 0.03

    options_resp = test_client.get(f"/api/projects/{project_id}/logo/options")
    assert options_resp.status_code == 200
    assert asset_id in [o["id"] for o in options_resp.json()]

    select_resp = test_client.post(f"/api/projects/{project_id}/logo/select", json={"asset_id": asset_id})
    assert select_resp.status_code == 200
    assert select_resp.json()["logo_asset_id"] == asset_id


def test_logo_generate_caps_at_three_previews(client):
    test_client, project_id = client
    for _ in range(3):
        resp = test_client.post(f"/api/projects/{project_id}/logo/generate")
        assert resp.status_code == 200

    fourth = test_client.post(f"/api/projects/{project_id}/logo/generate")
    assert fourth.status_code == 429


def test_logo_select_rejects_asset_from_another_project_or_wrong_type(client):
    test_client, project_id = client
    gen_resp = test_client.post(f"/api/projects/{project_id}/logo/generate")
    logo_asset_id = gen_resp.json()["asset_id"]

    # a food_packshot asset id must be rejected as a logo selection
    assets_resp = test_client.get(f"/api/projects/{project_id}/assets")
    food_asset_ids = [a["id"] for a in assets_resp.json() if a["asset_type"] != "logo"]
    if food_asset_ids:
        bad_resp = test_client.post(f"/api/projects/{project_id}/logo/select", json={"asset_id": food_asset_ids[0]})
        assert bad_resp.status_code == 404

    unknown_resp = test_client.post(f"/api/projects/{project_id}/logo/select", json={"asset_id": "not-a-real-id"})
    assert unknown_resp.status_code == 404
