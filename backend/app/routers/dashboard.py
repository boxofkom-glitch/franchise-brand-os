from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.engines.asset_engine import get_project_spend_cap_usd, get_project_spend_usd

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/{project_id}")
def get_dashboard(project_id: str, db: Session = Depends(get_db)):
    project = db.get(models.Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")

    concept = db.query(models.Concept).filter_by(project_id=project_id).first()
    menu_items = (
        db.query(models.MenuItem)
        .join(models.MenuCategory)
        .filter(models.MenuCategory.project_id == project_id)
        .all()
    )
    recipes = [item.recipe for item in menu_items if item.recipe]
    ratios = [r.food_cost_ratio for r in recipes if r.food_cost_status != "UNCOMPUTED"]
    rejected = [
        {"menu_item": next(i.name for i in menu_items if i.id == r.menu_item_id), "ratio": r.food_cost_ratio}
        for r in recipes
        if r.food_cost_status == "REJECT"
    ]
    assets = db.query(models.Asset).filter_by(project_id=project_id).all()
    runs = (
        db.query(models.WorkflowRun)
        .filter_by(project_id=project_id)
        .order_by(models.WorkflowRun.created_at.desc())
        .limit(30)
        .all()
    )

    return {
        "project": {
            "id": project.id,
            "name": project.name,
            "food_category": project.food_category,
            "status": project.status,
            "progress": project.progress,
            "logo_asset_id": project.logo_asset_id,
        },
        "concept_ready": concept is not None,
        "menu_items_count": len(menu_items),
        "recipes_count": len(recipes),
        "average_food_cost": round(sum(ratios) / len(ratios), 4) if ratios else None,
        "food_cost_max_ok": len(rejected) == 0,
        "rejected_recipes": rejected,
        "visuals_count": len(assets),
        "ai_spend_usd": get_project_spend_usd(db, project_id),
        "ai_spend_cap_usd": get_project_spend_cap_usd(db, project_id),
        "workflow_runs": [
            {"step": r.step, "status": r.status, "detail": r.detail, "created_at": r.created_at.isoformat()}
            for r in runs
        ],
    }
