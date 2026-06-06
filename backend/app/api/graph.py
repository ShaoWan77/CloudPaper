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
    concept_counts = {
        concept.id: sum(1 for edge in edges if edge.target_id == concept.id or edge.source_id == concept.id)
        for concept in concepts
    }
    node_lookup = {
        **{p.id: {"id": p.id, "label": p.title, "type": "paper", "meta": p.authors or p.venue, "degree": 0, "shared": False} for p in papers},
        **{c.id: {"id": c.id, "label": c.name, "type": "concept", "meta": c.category, "aliases": c.aliases or "", "degree": concept_counts.get(c.id, 0), "shared": concept_counts.get(c.id, 0) >= 2} for c in concepts},
    }
    for edge in edges:
        if edge.source_id in node_lookup:
            node_lookup[edge.source_id]["degree"] += 1
        if edge.target_id in node_lookup and node_lookup[edge.target_id]["type"] != "concept":
            node_lookup[edge.target_id]["degree"] += 1
    nodes = []
    nodes.extend(node_lookup[p.id] for p in papers)
    nodes.extend(node_lookup[c.id] for c in concepts)
    return {
        "nodes": nodes,
        "edges": [
            {
                "id": e.id,
                "source": e.source_id,
                "target": e.target_id,
                "source_label": node_lookup.get(e.source_id, {}).get("label", e.source_id),
                "source_type": node_lookup.get(e.source_id, {}).get("type", e.source_type),
                "target_label": node_lookup.get(e.target_id, {}).get("label", e.target_id),
                "target_type": node_lookup.get(e.target_id, {}).get("type", e.target_type),
                "relation": e.relation,
                "weight": e.weight,
            }
            for e in edges
        ],
    }
