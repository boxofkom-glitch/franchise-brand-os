import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.engines import export_engine, qa_engine
from app.engines.compliance_engine import determine_applicable_rules

router = APIRouter(prefix="/api/projects", tags=["qa_export"])

EXPORT_DIR = "./exports"


def _gather_project_bundle(db: Session, project_id: str) -> dict:
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id)
        .all()
    )
    menu_items_qa = [
        {"name": i.name, "selling_price": i.selling_price, "recipe": {"food_cost_status": i.recipe.food_cost_status} if i.recipe else None}
        for i in menu_items
    ]
    recipes_qa = [
        {
            "menu_item_name": i.recipe.menu_item.name,
            "food_cost_status": i.recipe.food_cost_status,
            "food_cost_ratio": i.recipe.food_cost_ratio,
            "ingredient_count": len(i.recipe.ingredients),
            "missing_prices": [
                ri.ingredient.name for ri in i.recipe.ingredients if not any(p.status == "ACTIVE" for p in ri.ingredient.prices)
            ],
        }
        for i in menu_items
        if i.recipe
    ]

    brand = db.query(models.BrandVersion).filter_by(project_id=project_id).order_by(models.BrandVersion.created_at.desc()).first()
    brand_dict = {"logo_concept": brand.logo_concept, "guidelines": brand.guidelines} if brand else None

    rules = db.query(models.LegalRule).filter_by(country=project.country).all()
    rule_dicts = [{"rule_code": r.rule_code, "applicability": r.applicability} for r in rules]
    context = {"sells_meat": True, "sells_alcohol": False, "delivery": True}
    applicable_codes = [r["rule_code"] for r in determine_applicable_rules(rule_dicts, context)]

    legal_docs = db.query(models.LegalDocument).filter_by(project_id=project_id).all()
    existing_codes = [d.rule_code for d in legal_docs]

    assets = db.query(models.Asset).filter_by(project_id=project_id).all()
    assets_qa = [{"id": a.id, "status": a.status, "file_path": a.file_path} for a in assets]

    return {
        "project": project,
        "menu_items_qa": menu_items_qa,
        "recipes_qa": recipes_qa,
        "brand_dict": brand_dict,
        "applicable_codes": applicable_codes,
        "existing_codes": existing_codes,
        "assets_qa": assets_qa,
    }


@router.get("/{project_id}/qa")
def run_project_qa(project_id: str, db: Session = Depends(get_db)):
    bundle = _gather_project_bundle(db, project_id)
    report = qa_engine.run_qa(
        bundle["menu_items_qa"],
        bundle["recipes_qa"],
        bundle["brand_dict"],
        bundle["applicable_codes"],
        bundle["existing_codes"],
        bundle["assets_qa"],
    )
    return {
        "passed": report.passed,
        "findings": [{"check": f.check, "severity": f.severity, "message": f.message} for f in report.findings],
    }


@router.post("/{project_id}/export")
def export_project(project_id: str, db: Session = Depends(get_db)):
    bundle = _gather_project_bundle(db, project_id)
    project = bundle["project"]

    report = qa_engine.run_qa(
        bundle["menu_items_qa"],
        bundle["recipes_qa"],
        bundle["brand_dict"],
        bundle["applicable_codes"],
        bundle["existing_codes"],
        bundle["assets_qa"],
    )
    if not report.passed:
        raise HTTPException(
            422,
            {
                "message": "Export blocked by QA",
                "findings": [f.message for f in report.blocking_findings],
            },
        )

    menu_categories = db.query(models.MenuCategory).filter_by(project_id=project_id).all()
    menu_payload = []
    for cat in menu_categories:
        items_payload = []
        for item in cat.items:
            recipe_payload = None
            if item.recipe:
                recipe_payload = {
                    "recipe_cost": item.recipe.recipe_cost,
                    "food_cost_ratio": item.recipe.food_cost_ratio,
                    "food_cost_status": item.recipe.food_cost_status,
                    "allergens": item.recipe.allergens,
                    "procedure": item.recipe.procedure,
                }
            items_payload.append(
                {"name": item.name, "description": item.description, "selling_price": item.selling_price, "recipe": recipe_payload}
            )
        menu_payload.append({"category": cat.name, "items": items_payload})

    brand = db.query(models.BrandVersion).filter_by(project_id=project_id).order_by(models.BrandVersion.created_at.desc()).first()
    packaging = db.query(models.Packaging).filter_by(project_id=project_id).all()
    legal_documents = db.query(models.LegalDocument).filter_by(project_id=project_id).all()
    procedures = db.query(models.Procedure).filter_by(project_id=project_id).all()
    financial_models = db.query(models.FinancialModel).filter_by(project_id=project_id).all()
    assets = db.query(models.Asset).filter_by(project_id=project_id).all()

    project_data = {
        "name": project.name,
        "brand": {
            "logo_concept": brand.logo_concept,
            "naming_rationale": brand.naming_rationale,
            "voice_and_tone": brand.voice_and_tone,
            "guidelines": brand.guidelines,
        }
        if brand
        else {},
        "menu": menu_payload,
        "packaging": [
            {"item_type": p.item_type, "material": p.material, "cost_estimate": p.cost_estimate, "recommendation_reason": p.recommendation_reason}
            for p in packaging
        ],
        "legal_documents": [{"rule_code": d.rule_code, "title": d.title, "content": d.content, "status": d.status} for d in legal_documents],
        "procedures": [{"section": p.section, "title": p.title, "steps": p.steps} for p in procedures],
        "finance_scenarios": {m.scenario: {"assumptions": m.assumptions, "results": m.results} for m in financial_models},
        "assets": [
            {"id": a.id, "asset_type": a.asset_type, "channel": a.channel, "file_path": a.file_path, "version": a.version}
            for a in assets
        ],
    }

    os.makedirs(EXPORT_DIR, exist_ok=True)
    result = export_engine.build_master_pack(EXPORT_DIR, project_data, report)

    return {"zip_path": result.zip_path, "download_url": f"/api/projects/{project_id}/export/download"}


@router.get("/{project_id}/export/download")
def download_export(project_id: str, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    code = export_engine.derive_brand_code(project.name)
    zip_path = os.path.join(EXPORT_DIR, f"{code}_MASTER_PACK.zip")
    if not os.path.exists(zip_path):
        raise HTTPException(404, "No export generated yet — POST /export first")
    return FileResponse(zip_path, filename=os.path.basename(zip_path), media_type="application/zip")
