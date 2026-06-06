from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ArxivImportRequest(BaseModel):
    url: str


class TaskOut(BaseModel):
    id: str
    paper_id: Optional[str]
    kind: str
    status: str
    message: str
    progress: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaperOut(BaseModel):
    id: str
    title: str
    authors: str
    year: Optional[int]
    venue: str
    arxiv_id: Optional[str]
    abstract: str
    status: str
    has_pdf: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaperUpdate(BaseModel):
    title: Optional[str] = None
    authors: Optional[str] = None
    year: Optional[int] = None
    venue: Optional[str] = None
    abstract: Optional[str] = None
    arxiv_id: Optional[str] = None


class PaperDetail(PaperOut):
    note_markdown: Optional[str] = None
    concepts: List[Dict[str, Any]] = []


class ConceptOut(BaseModel):
    id: str
    name: str
    definition: str
    explanation: str
    category: str
    aliases: str = ""
    paper_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class QARequest(BaseModel):
    question: str


class QAResponse(BaseModel):
    answer: str
    session_id: str


class GraphOut(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
