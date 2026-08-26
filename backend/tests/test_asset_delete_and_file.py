import os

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
def client(tmp_path):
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

    menu_item = seed_db.query(models.MenuItem).first()
    fake_image_path = tmp_path / "fake.png"
    fake_image_path.write_bytes(b"not a real png but bytes")
    asset = models.Asset(
        project_id=project.id,
        asset_type="food_packshot",
        menu_item_id=menu_item.id,
        file_path=str(fake_image_path),
        status="generated",
        cost_estimate_usd=0.04,
    )
    seed_db.add(asset)
    seed_db.commit()

    project_id = project.id
    asset_id = asset.id
    seed_db.close()

    with TestClient(app) as test_client:
        yield test_client, project_id, asset_id, str(fake_image_path)

    app.dependency_overrides.clear()


def test_get_asset_file_serves_the_image_bytes(client):
    test_client, project_id, asset_id, path = client
    resp = test_client.get(f"/api/projects/{project_id}/assets/{asset_id}/file")
    assert resp.status_code == 200
    assert resp.content == b"not a real png but bytes"


def test_delete_asset_removes_db_row_and_file(client):
    test_client, project_id, asset_id, path = client
    assert os.path.exists(path)

    resp = test_client.delete(f"/api/projects/{project_id}/assets/{asset_id}")
    assert resp.status_code == 200
    assert not os.path.exists(path)

    list_resp = test_client.get(f"/api/projects/{project_id}/assets")
    assert asset_id not in [a["id"] for a in list_resp.json()]


def test_get_asset_file_404_for_unknown_asset(client):
    test_client, project_id, asset_id, path = client
    resp = test_client.get(f"/api/projects/{project_id}/assets/not-a-real-id/file")
    assert resp.status_code == 404
