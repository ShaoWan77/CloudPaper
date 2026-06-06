from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import ConceptOut
from app.database import get_db
from app.models import Concept, Paper, PaperConcept

router = APIRouter(prefix="/concepts", tags=["concepts"])


@router.get("", response_model=list[ConceptOut])
def list_concepts(db: Session = Depends(get_db)):
    concepts = db.query(Concept).order_by(Concept.name.asc()).all()
    counts = {
        concept.id: db.query(PaperConcept).filter(PaperConcept.concept_id == concept.id).count()
        for concept in concepts
    }
    return [
        {
            "id": concept.id,
            "name": concept.name,
            "definition": concept.definition,
            "explanation": concept.explanation,
            "category": concept.category,
            "aliases": concept.aliases or "",
            "paper_count": counts.get(concept.id, 0),
            "created_at": concept.created_at,
        }
        for concept in concepts
    ]


@router.get("/{concept_id}")
def get_concept(concept_id: str, db: Session = Depends(get_db)):
    concept = db.query(Concept).filter(Concept.id == concept_id).first()
    if concept is None:
        raise HTTPException(status_code=404, detail="Concept not found")
    links = db.query(PaperConcept).filter(PaperConcept.concept_id == concept.id).all()
    paper_ids = [link.paper_id for link in links]
    papers = []
    if paper_ids:
        papers = db.query(Paper).filter(Paper.id.in_(paper_ids)).all()
    return {
        "id": concept.id,
        "name": concept.name,
        "definition": concept.definition,
        "explanation": concept.explanation,
        "category": concept.category,
        "aliases": concept.aliases or "",
        "paper_count": len(papers),
        "papers": [{"id": p.id, "title": p.title, "year": p.year} for p in papers],
    }
