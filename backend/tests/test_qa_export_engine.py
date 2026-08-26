import os
import shutil
import tempfile
import zipfile

import pytest

from app.engines import export_engine, qa_engine


def make_ok_bundle():
    menu_items = [{"name": "The Original", "selling_price": 10.90, "recipe": {"food_cost_status": "OK"}}]
    recipes = [
        {
            "menu_item_name": "The Original",
            "food_cost_status": "OK",
            "food_cost_ratio": 0.22,
            "ingredient_count": 3,
            "missing_prices": [],
        }
    ]
    brand = {"logo_concept": "x", "guidelines": {"a": 1}}
    return menu_items, recipes, brand


def test_qa_passes_when_everything_is_clean():
    menu_items, recipes, brand = make_ok_bundle()
    report = qa_engine.run_qa(menu_items, recipes, brand, ["FR-PRICE-DISPLAY"], ["FR-PRICE-DISPLAY"], [])
    assert report.passed is True
    assert report.blocking_findings == []


def test_qa_blocks_on_food_cost_reject():
    menu_items, recipes, brand = make_ok_bundle()
    recipes[0]["food_cost_status"] = "REJECT"
    recipes[0]["food_cost_ratio"] = 0.42
    report = qa_engine.run_qa(menu_items, recipes, brand, [], [], [])
    assert report.passed is False
    assert any(f.check == "food_cost_qa" for f in report.blocking_findings)


def test_qa_blocks_on_missing_recipe():
    menu_items, recipes, brand = make_ok_bundle()
    menu_items[0]["recipe"] = None
    report = qa_engine.run_qa(menu_items, recipes, brand, [], [], [])
    assert report.passed is False
    assert any(f.check == "menu_qa" for f in report.blocking_findings)


def test_qa_blocks_on_missing_legal_document():
    menu_items, recipes, brand = make_ok_bundle()
    report = qa_engine.run_qa(menu_items, recipes, brand, ["FR-PRICE-DISPLAY"], [], [])
    assert report.passed is False
    assert any(f.check == "legal_qa" for f in report.blocking_findings)


def test_export_is_blocked_when_qa_fails():
    menu_items, recipes, brand = make_ok_bundle()
    recipes[0]["food_cost_status"] = "REJECT"
    report = qa_engine.run_qa(menu_items, recipes, brand, [], [], [])
    with tempfile.TemporaryDirectory() as tmp:
        with pytest.raises(export_engine.ExportBlockedError):
            export_engine.build_master_pack(tmp, {"name": "Urban Crousty"}, report)


def test_export_builds_zip_with_expected_structure_when_qa_passes():
    menu_items, recipes, brand = make_ok_bundle()
    report = qa_engine.run_qa(menu_items, recipes, brand, ["FR-PRICE-DISPLAY"], ["FR-PRICE-DISPLAY"], [])

    project_data = {
        "name": "Urban Crousty",
        "brand": brand,
        "menu": [
            {
                "category": "bowls",
                "items": [
                    {
                        "name": "The Original",
                        "description": "signature bowl",
                        "selling_price": 10.90,
                        "recipe": {
                            "recipe_cost": 2.4,
                            "food_cost_ratio": 0.22,
                            "food_cost_status": "OK",
                            "allergens": ["gluten"],
                            "procedure": "step 1\nstep 2",
                        },
                    }
                ],
            }
        ],
        "packaging": [],
        "legal_documents": [],
        "procedures": [],
        "finance_scenarios": {},
        "assets": [],
    }

    with tempfile.TemporaryDirectory() as tmp:
        result = export_engine.build_master_pack(tmp, project_data, report)
        assert os.path.exists(result.zip_path)
        assert os.path.isdir(result.folder_path)
        for sub in export_engine.MASTER_PACK_FOLDERS:
            assert os.path.isdir(os.path.join(result.folder_path, sub))

        with zipfile.ZipFile(result.zip_path) as zf:
            names = zf.namelist()
        assert any("02_MENU" in n and "MENU-MASTER" in n for n in names)
        assert any("03_RECIPES" in n for n in names)


def test_brand_code_derivation():
    assert export_engine.derive_brand_code("Urban Crousty") == "UC"
