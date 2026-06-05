from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import GraphOut
from app.database import get_db
from app.models import Concept, GraphEdge, Paper

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("", response_model=GraphOut)
def get_graph(db: Session = Depends(get_db)):
    papers = db.query(Paper).all()
    concepts = db.query(Concept).all()
    edges = db.query(GraphEdge).all()
    nodes = []
    nodes.extend({"id": p.id, "label": p.title, "type": "paper"} for p in papers)
    nodes.extend({"id": c.id, "label": c.name, "type": "concept"} for c in concepts)
    return {
        "nodes": nodes,
        "edges": [
            {
                "id": e.id,
                "source": e.source_id,
                "target": e.target_id,
                "relation": e.relation,
                "weight": e.weight,
            }
            for e in edges
        ],
    }
