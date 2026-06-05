from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import QARequest, QAResponse
from app.database import get_db
from app.models import Concept, Paper, PaperConcept, QASession
from app.services.qa_service import answer_question

router = APIRouter(prefix="/qa", tags=["qa"])


@router.post("/papers/{paper_id}", response_model=QAResponse)
def ask_paper(paper_id: str, request: QARequest, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    note = paper.note.markdown if paper.note else ""
    links = db.query(PaperConcept).filter(PaperConcept.paper_id == paper.id).all()
    concept_ids = [link.concept_id for link in links]
    concepts_text = ""
    if concept_ids:
        concepts = db.query(Concept).filter(Concept.id.in_(concept_ids)).all()
        concepts_text = "\n".join(f"- {c.name}: {c.definition}" for c in concepts)

    answer, context = answer_question(paper.title, note, paper.full_text, concepts_text, request.question)
    session = QASession(paper_id=paper.id, question=request.question, answer=answer, context=context)
    db.add(session)
    db.commit()
    db.refresh(session)
    return QAResponse(answer=answer, session_id=session.id)
