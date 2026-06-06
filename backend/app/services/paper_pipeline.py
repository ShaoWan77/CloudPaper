from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.config import PAPERS_DIR
from app.models import Concept, GraphEdge, Paper, PaperConcept, PaperNote, Task
from app.services.arxiv_service import download_pdf, fetch_arxiv_metadata
from app.services.concept_matcher import add_concept_alias, find_existing_concept
from app.services.deepseek_service import generate_paper_note
from app.services.note_generator import generate_note
from app.services.pdf_parser import extract_pdf_text


def _set_task(db: Session, task: Task, status: str, progress: int, message: str) -> None:
    task.status = status
    task.progress = progress
    task.message = message
    db.add(task)
    db.commit()
    db.refresh(task)


def _upsert_concepts(db: Session, paper: Paper, generated) -> None:
    for item in generated.concepts:
        concept = find_existing_concept(db, item.name)
        if concept is None:
            concept = Concept(
                name=item.name,
                definition=item.definition,
                explanation=item.definition,
                category=item.category,
                aliases="",
            )
            db.add(concept)
            db.commit()
            db.refresh(concept)
        else:
            add_concept_alias(concept, item.name)
            if not concept.definition and item.definition:
                concept.definition = item.definition
            if not concept.explanation and item.definition:
                concept.explanation = item.definition
            db.add(concept)
            db.commit()
            db.refresh(concept)

        exists = (
            db.query(PaperConcept)
            .filter(PaperConcept.paper_id == paper.id, PaperConcept.concept_id == concept.id)
            .first()
        )
        if exists is None:
            db.add(
                PaperConcept(
                    paper_id=paper.id,
                    concept_id=concept.id,
                    importance=item.importance,
                    evidence=item.evidence,
                )
            )

        edge_exists = (
            db.query(GraphEdge)
            .filter(GraphEdge.source_id == paper.id, GraphEdge.target_id == concept.id)
            .first()
        )
        if edge_exists is None:
            db.add(
                GraphEdge(
                    source_id=paper.id,
                    source_type="paper",
                    target_id=concept.id,
                    target_type="concept",
                    relation="mentions",
                    weight=float(item.importance),
                )
            )
    db.commit()


def _cleanup_paper_concepts(db: Session, paper: Paper) -> None:
    linked_concept_ids = [
        row[0]
        for row in db.query(PaperConcept.concept_id).filter(PaperConcept.paper_id == paper.id).all()
    ]
    db.query(PaperConcept).filter(PaperConcept.paper_id == paper.id).delete(synchronize_session=False)
    db.query(GraphEdge).filter(GraphEdge.source_id == paper.id).delete(synchronize_session=False)

    for concept_id in linked_concept_ids:
        still_used = db.query(PaperConcept).filter(PaperConcept.concept_id == concept_id).first()
        if still_used is None:
            db.query(GraphEdge).filter(
                (GraphEdge.source_id == concept_id) | (GraphEdge.target_id == concept_id)
            ).delete(synchronize_session=False)
            db.query(Concept).filter(Concept.id == concept_id).delete(synchronize_session=False)
    db.commit()


async def regenerate_note_for_paper(db: Session, paper: Paper, task: Task | None = None) -> Paper:
    if task is not None:
        _set_task(db, task, "running", 15, "Preparing paper text")

    if not paper.full_text and paper.file_path:
        if task is not None:
            _set_task(db, task, "running", 30, "Extracting PDF text")
        paper.full_text = extract_pdf_text(paper.file_path)
        db.add(paper)
        db.commit()
        db.refresh(paper)

    if not paper.full_text and not paper.abstract:
        raise ValueError("Paper has no text or abstract for note generation")

    if task is not None:
        _set_task(db, task, "running", 45, "Regenerating comprehensive note")
    generated = await generate_paper_note(paper.title, paper.authors, paper.year, paper.abstract, paper.full_text)
    if generated is None:
        generated = generate_note(paper.title, paper.authors, paper.year, paper.abstract, paper.full_text)

    if task is not None:
        _set_task(db, task, "running", 72, "Removing old concept links")
    _cleanup_paper_concepts(db, paper)

    db.query(PaperNote).filter(PaperNote.paper_id == paper.id).delete(synchronize_session=False)
    db.commit()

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
    paper.status = "ready"
    db.add(paper)
    db.commit()
    db.refresh(paper)

    if task is not None:
        _set_task(db, task, "running", 88, "Rebuilding concept graph")
    _upsert_concepts(db, paper, generated)

    if task is not None:
        task.paper_id = paper.id
        _set_task(db, task, "completed", 100, "Note regenerated successfully")
    return paper


async def import_from_arxiv(db: Session, arxiv_url: str, task: Task) -> Paper:
    _set_task(db, task, "running", 10, "Fetching arXiv metadata")
    meta = await fetch_arxiv_metadata(arxiv_url)
    paper = Paper(
        title=meta.title,
        authors=meta.authors,
        year=meta.year,
        venue="arXiv",
        arxiv_id=meta.arxiv_id,
        abstract=meta.abstract,
        pdf_url=meta.pdf_url,
        status="processing",
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)
    task.paper_id = paper.id
    db.commit()

    paper_dir = PAPERS_DIR / paper.id
    paper_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = paper_dir / "source.pdf"

    _set_task(db, task, "running", 35, "Downloading PDF")
    await download_pdf(meta.pdf_url, pdf_path)
    paper.file_path = str(pdf_path)

    _set_task(db, task, "running", 55, "Extracting PDF text")
    full_text = extract_pdf_text(pdf_path)
    paper.full_text = full_text

    _set_task(db, task, "running", 75, "Generating structured note and concepts")
    generated = await generate_paper_note(paper.title, paper.authors, paper.year, paper.abstract, full_text)
    if generated is None:
        generated = generate_note(paper.title, paper.authors, paper.year, paper.abstract, full_text)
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
    paper.status = "ready"
    db.add(paper)
    db.commit()

    _upsert_concepts(db, paper, generated)
    _set_task(db, task, "completed", 100, "Paper imported successfully")
    return paper


async def import_from_pdf(db: Session, pdf_file_path: str, original_name: str, task: Task) -> Paper:
    _set_task(db, task, "running", 15, "Creating paper record")
    title = Path(original_name).stem.replace("_", " ").replace("-", " ").title()
    paper = Paper(title=title, venue="Uploaded PDF", file_path=pdf_file_path, status="processing")
    db.add(paper)
    db.commit()
    db.refresh(paper)
    task.paper_id = paper.id
    db.commit()

    _set_task(db, task, "running", 50, "Extracting PDF text")
    full_text = extract_pdf_text(pdf_file_path)
    paper.full_text = full_text

    _set_task(db, task, "running", 75, "Generating structured note and concepts")
    generated = await generate_paper_note(paper.title, paper.authors, paper.year, paper.abstract, full_text)
    if generated is None:
        generated = generate_note(paper.title, paper.authors, paper.year, paper.abstract, full_text)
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
    paper.status = "ready"
    db.add(paper)
    db.commit()

    _upsert_concepts(db, paper, generated)
    _set_task(db, task, "completed", 100, "PDF imported successfully")
    return paper
