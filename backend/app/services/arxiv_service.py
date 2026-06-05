from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import httpx


@dataclass
class ArxivPaper:
    arxiv_id: str
    title: str
    authors: str
    abstract: str
    year: int | None
    pdf_url: str


def extract_arxiv_id(value: str) -> str | None:
    patterns = [
        r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5})(?:v\d+)?",
        r"([0-9]{4}\.[0-9]{4,5})(?:v\d+)?",
    ]
    for pattern in patterns:
        match = re.search(pattern, value)
        if match:
            return match.group(1)
    return None


async def fetch_arxiv_metadata(arxiv_url: str) -> ArxivPaper:
    arxiv_id = extract_arxiv_id(arxiv_url)
    if not arxiv_id:
        raise ValueError("Invalid arXiv URL or identifier")

    api_url = f"https://export.arxiv.org/api/query?id_list={arxiv_id}"
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(api_url)
        response.raise_for_status()

    root = ET.fromstring(response.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        raise ValueError(f"arXiv paper not found: {arxiv_id}")

    title = " ".join((entry.findtext("atom:title", default="Untitled", namespaces=ns) or "").split())
    abstract = " ".join((entry.findtext("atom:summary", default="", namespaces=ns) or "").split())
    published = entry.findtext("atom:published", default="", namespaces=ns) or ""
    year = int(published[:4]) if published[:4].isdigit() else None
    authors = []
    for author in entry.findall("atom:author", ns):
        name = author.findtext("atom:name", default="", namespaces=ns)
        if name:
            authors.append(name)

    return ArxivPaper(
        arxiv_id=arxiv_id,
        title=title,
        authors=", ".join(authors),
        abstract=abstract,
        year=year,
        pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
    )


async def download_pdf(pdf_url: str, output_path) -> None:
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        response = await client.get(pdf_url)
        response.raise_for_status()
    output_path.write_bytes(response.content)
