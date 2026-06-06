from __future__ import annotations

from pathlib import Path
from shutil import rmtree

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.schemas import ArxivImportRequest, PaperDetail, PaperOut, PaperUpdate, TaskOut
from app.config import PAPERS_DIR
from app.database import SessionLocal, get_db
from app.models import Concept, GraphEdge, Paper, PaperConcept, PaperNote, QASession, Task
from app.services.deepseek_service import generate_paper_note
from app.services.note_generator import generate_note
from app.services.paper_pipeline import _cleanup_paper_concepts, _upsert_concepts, import_from_arxiv, import_from_pdf, regenerate_note_for_paper

router = APIRouter(prefix="/papers", tags=["papers"])


def _paper_has_pdf(paper: Paper) -> bool:
    return bool(paper.file_path and Path(paper.file_path).exists())


def _paper_out(paper: Paper) -> dict:
    return {
        "id": paper.id,
        "title": paper.title,
        "authors": paper.authors,
        "year": paper.year,
        "venue": paper.venue,
        "arxiv_id": paper.arxiv_id,
        "abstract": paper.abstract,
        "status": paper.status,
        "has_pdf": _paper_has_pdf(paper),
        "created_at": paper.created_at,
        "updated_at": paper.updated_at,
    }


async def _run_arxiv_task(task_id: str, url: str) -> None:
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if task is None:
            return
        try:
            await import_from_arxiv(db, url, task)
        except Exception as exc:  # noqa: BLE001
            task.status = "failed"
            task.message = str(exc)
            task.progress = 100
            if task.paper_id:
                paper = db.query(Paper).filter(Paper.id == task.paper_id).first()
                if paper:
                    paper.status = "failed"
                    db.add(paper)
            db.add(task)
            db.commit()
    finally:
        db.close()


async def _run_pdf_task(task_id: str, pdf_path: str, original_name: str) -> None:
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if task is None:
            return
        try:
            await import_from_pdf(db, pdf_path, original_name, task)
        except Exception as exc:  # noqa: BLE001
            task.status = "failed"
            task.message = str(exc)
            task.progress = 100
            if task.paper_id:
                paper = db.query(Paper).filter(Paper.id == task.paper_id).first()
                if paper:
                    paper.status = "failed"
                    db.add(paper)
            db.add(task)
            db.commit()
    finally:
        db.close()


async def _run_regenerate_task(task_id: str, paper_id: str) -> None:
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        paper = db.query(Paper).filter(Paper.id == paper_id).first()
        if task is None or paper is None:
            return
        try:
            await regenerate_note_for_paper(db, paper, task)
        except Exception as exc:  # noqa: BLE001
            task.status = "failed"
            task.message = str(exc)
            task.progress = 100
            if paper:
                paper.status = "failed"
                db.add(paper)
            db.add(task)
            db.commit()
    finally:
        db.close()


@router.post("/import/arxiv", response_model=TaskOut)
async def import_arxiv(request: ArxivImportRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    task = Task(kind="import_arxiv", status="pending", message="Task created", progress=0)
    db.add(task)
    db.commit()
    db.refresh(task)
    background_tasks.add_task(_run_arxiv_task, task.id, request.url)
    return task


@router.post("/import/pdf", response_model=TaskOut)
async def upload_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    task = Task(kind="import_pdf", status="pending", message="Task created", progress=0)
    db.add(task)
    db.commit()
    db.refresh(task)

    paper_dir = PAPERS_DIR / task.id
    paper_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = paper_dir / "source.pdf"
    pdf_path.write_bytes(await file.read())

    background_tasks.add_task(_run_pdf_task, task.id, str(pdf_path), file.filename)
    return task


@router.post("/demo", response_model=PaperOut)
async def create_demo_paper(db: Session = Depends(get_db)):
    demo_text = (
        "Cloud computing enables elastic resource provisioning through virtualization, containers, "
        "microservices, object storage and distributed systems. This demo paper studies a cloud-native "
        "paper knowledge base built with a backend API, asynchronous worker model, object storage, "
        "load balancing and fault tolerance. The method uses a pipeline to ingest papers, extract text, "
        "generate notes, maintain concepts and answer questions with retrieval-augmented generation. "
        "Experiments show that decoupling the API from paper workers improves scalability and makes the "
        "system easier to deploy on Kubernetes. Limitations include the cost of LLM calls and the need for "
        "better vector database retrieval."
    )
    paper = Paper(
        title="CloudPaper: A Cloud-Native Paper Knowledge Base",
        authors="Course Project Demo",
        year=2026,
        venue="Cloud Computing Course",
        abstract=demo_text[:420],
        full_text=demo_text,
        status="ready",
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    generated = await generate_paper_note(paper.title, paper.authors, paper.year, paper.abstract, paper.full_text)
    if generated is None:
        generated = generate_note(paper.title, paper.authors, paper.year, paper.abstract, paper.full_text)
    note = PaperNote(
        paper_id=paper.id,
        markdown=generated.markdown,
        summary=generated.summary,
        contribution=generated.contribution,
        method=generated.method,
        experiments=generated.experiments,
        limitations=generated.limitations,
    )
    db.add(note)
    db.commit()
    _upsert_concepts(db, paper, generated)
    db.refresh(paper)
    return _paper_out(paper)


@router.get("", response_model=list[PaperOut])
def list_papers(db: Session = Depends(get_db)):
    papers = db.query(Paper).order_by(Paper.created_at.desc()).all()
    return [_paper_out(paper) for paper in papers]


@router.get("/{paper_id}/pdf")
def get_paper_pdf(paper_id: str, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    if not paper.file_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    pdf_path = Path(paper.file_path)
    if not pdf_path.exists() or not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"{paper.title or paper.id}.pdf")


@router.post("/{paper_id}/regenerate", response_model=TaskOut)
async def regenerate_paper_note(paper_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")
    task = Task(kind="regenerate_note", status="pending", message="Regeneration task created", progress=0, paper_id=paper.id)
    paper.status = "processing"
    db.add(task)
    db.add(paper)
    db.commit()
    db.refresh(task)
    background_tasks.add_task(_run_regenerate_task, task.id, paper.id)
    return task


@router.get("/{paper_id}", response_model=PaperDetail)
def get_paper(paper_id: str, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")

    links = db.query(PaperConcept).filter(PaperConcept.paper_id == paper.id).all()
    concept_ids = [link.concept_id for link in links]
    concepts = []
    if concept_ids:
        for concept in db.query(Concept).filter(Concept.id.in_(concept_ids)).all():
            concepts.append({"id": concept.id, "name": concept.name, "definition": concept.definition})

    return PaperDetail(
        id=paper.id,
        title=paper.title,
        authors=paper.authors,
        year=paper.year,
        venue=paper.venue,
        arxiv_id=paper.arxiv_id,
        abstract=paper.abstract,
        status=paper.status,
        has_pdf=_paper_has_pdf(paper),
        created_at=paper.created_at,
        updated_at=paper.updated_at,
        note_markdown=paper.note.markdown if paper.note else None,
        concepts=concepts,
    )


@router.patch("/{paper_id}", response_model=PaperDetail)
def update_paper(paper_id: str, request: PaperUpdate, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")

    data = request.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field in {"title", "authors", "venue", "abstract"} and value is not None:
            value = value.strip()
        setattr(paper, field, value)

    db.add(paper)
    db.commit()
    db.refresh(paper)
    return get_paper(paper.id, db)


@router.delete("/{paper_id}", status_code=204)
def delete_paper(paper_id: str, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if paper is None:
        raise HTTPException(status_code=404, detail="Paper not found")

    file_path = paper.file_path

    _cleanup_paper_concepts(db, paper)
    db.query(GraphEdge).filter(
        (GraphEdge.source_id == paper.id) | (GraphEdge.target_id == paper.id)
    ).delete(synchronize_session=False)
    db.query(QASession).filter(QASession.paper_id == paper.id).delete(synchronize_session=False)

    db.delete(paper)
    db.commit()

    paths_to_remove = [PAPERS_DIR / paper_id]
    if file_path:
        try:
            stored_path = Path(file_path)
            if stored_path.name:
                paths_to_remove.append(stored_path.parent)
        except TypeError:
            pass
    for path in paths_to_remove:
        if not path.exists() or not path.is_dir():
            continue
        resolved_path = path.resolve()
        resolved_papers_dir = PAPERS_DIR.resolve()
        if resolved_path == resolved_papers_dir or resolved_papers_dir not in resolved_path.parents:
            continue
        rmtree(resolved_path, ignore_errors=True)

    return Response(status_code=204)
