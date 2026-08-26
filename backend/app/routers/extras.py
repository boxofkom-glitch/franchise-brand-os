from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.database import get_db

router = APIRouter(prefix="/api/projects", tags=["extras"])


@router.get("/{project_id}/packaging")
def get_packaging(project_id: str, db: Session = Depends(get_db)):
    items = db.query(models.Packaging).filter_by(project_id=project_id).all()
    return [
        {"item_type": p.item_type, "material": p.material, "reason": p.recommendation_reason, "cost_estimate": p.cost_estimate, "status": p.status}
        for p in items
    ]


@router.get("/{project_id}/operations")
def get_operations(project_id: str, db: Session = Depends(get_db)):
    procs = db.query(models.Procedure).filter_by(project_id=project_id).all()
    return [{"section": p.section, "title": p.title, "steps": p.steps, "status": p.status} for p in procs]


@router.get("/{project_id}/legal")
def get_legal(project_id: str, db: Session = Depends(get_db)):
    docs = db.query(models.LegalDocument).filter_by(project_id=project_id).all()
    return [{"rule_code": d.rule_code, "title": d.title, "content": d.content, "status": d.status} for d in docs]


@router.get("/{project_id}/finance")
def get_finance(project_id: str, db: Session = Depends(get_db)):
    models_ = db.query(models.FinancialModel).filter_by(project_id=project_id).all()
    if not models_:
        raise HTTPException(404, "No financial model generated yet")
    return [{"scenario": m.scenario, "assumptions": m.assumptions, "results": m.results} for m in models_]
