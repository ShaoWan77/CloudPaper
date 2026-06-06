from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class Paper(Base):
    __tablename__ = "papers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("paper"))
    title: Mapped[str] = mapped_column(String, default="Untitled Paper")
    authors: Mapped[str] = mapped_column(Text, default="")
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    venue: Mapped[str] = mapped_column(String, default="Unknown")
    arxiv_id: Mapped[Optional[str]] = mapped_column(String, nullable=True, index=True)
    abstract: Mapped[str] = mapped_column(Text, default="")
    pdf_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    full_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    note: Mapped[PaperNote] = relationship("PaperNote", back_populates="paper", cascade="all, delete-orphan", uselist=False)


class PaperNote(Base):
    __tablename__ = "paper_notes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("note"))
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), index=True)
    markdown: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    contribution: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(Text, default="")
    experiments: Mapped[str] = mapped_column(Text, default="")
    limitations: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    paper: Mapped[Paper] = relationship(back_populates="note")


class Concept(Base):
    __tablename__ = "concepts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("concept"))
    name: Mapped[str] = mapped_column(String, unique=True, index=True)
    definition: Mapped[str] = mapped_column(Text, default="")
    explanation: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String, default="general")
    aliases: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PaperConcept(Base):
    __tablename__ = "paper_concepts"
    __table_args__ = (UniqueConstraint("paper_id", "concept_id", name="uq_paper_concept"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("pc"))
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), index=True)
    concept_id: Mapped[str] = mapped_column(ForeignKey("concepts.id"), index=True)
    importance: Mapped[int] = mapped_column(Integer, default=1)
    evidence: Mapped[str] = mapped_column(Text, default="")


class GraphEdge(Base):
    __tablename__ = "graph_edges"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("edge"))
    source_id: Mapped[str] = mapped_column(String, index=True)
    source_type: Mapped[str] = mapped_column(String, index=True)
    target_id: Mapped[str] = mapped_column(String, index=True)
    target_type: Mapped[str] = mapped_column(String, index=True)
    relation: Mapped[str] = mapped_column(String, default="mentions")
    weight: Mapped[float] = mapped_column(Float, default=1.0)


class QASession(Base):
    __tablename__ = "qa_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("qa"))
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: new_id("task"))
    paper_id: Mapped[Optional[str]] = mapped_column(ForeignKey("papers.id"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String, default="import_paper")
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    message: Mapped[str] = mapped_column(Text, default="")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
