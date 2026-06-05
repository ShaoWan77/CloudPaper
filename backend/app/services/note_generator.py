from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "into",
    "using", "based", "paper", "method", "model", "results", "approach", "data", "show",
    "can", "has", "have", "their", "our", "its", "than", "more", "these", "those",
}

TECH_TERMS = {
    "cloud computing": "A computing paradigm that provides scalable resources and services over networks.",
    "distributed system": "A system whose components run on multiple machines and coordinate through communication.",
    "serverless": "A cloud execution model where infrastructure management is hidden and compute is event driven.",
    "container": "A lightweight packaging unit that bundles application code and dependencies.",
    "kubernetes": "A platform for orchestration, scheduling and management of containerized workloads.",
    "microservice": "A small independently deployable service focused on a bounded business capability.",
    "load balancing": "A technique for distributing requests across multiple backend instances.",
    "fault tolerance": "The ability of a system to continue operating when some components fail.",
    "scalability": "The ability of a system to handle growing workload by adding resources.",
    "virtualization": "The abstraction of physical computing resources into isolated virtual resources.",
    "mapreduce": "A distributed programming model for processing large datasets with map and reduce phases.",
    "object storage": "A storage architecture that manages data as objects with metadata and identifiers.",
    "vector database": "A database optimized for storing and searching embedding vectors.",
    "rag": "Retrieval-Augmented Generation combines retrieval with language model generation.",
    "transformer": "A neural architecture based on self-attention and feed-forward layers.",
    "attention": "A mechanism that dynamically weights information according to relevance.",
}


@dataclass
class GeneratedConcept:
    name: str
    definition: str
    category: str
    evidence: str
    importance: int


@dataclass
class GeneratedNote:
    summary: str
    contribution: str
    method: str
    experiments: str
    limitations: str
    markdown: str
    concepts: list[GeneratedConcept]
    questions: list[str]


def _sentences(text: str, limit: int = 8) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    items = re.split(r"(?<=[.!?])\s+", cleaned)
    return [item.strip() for item in items if len(item.strip()) > 30][:limit]


def _extract_keywords(text: str, limit: int = 8) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    counts = Counter(w for w in words if w not in STOPWORDS)
    return [word for word, _ in counts.most_common(limit)]


def _extract_concepts(text: str) -> list[GeneratedConcept]:
    lower = text.lower()
    concepts: list[GeneratedConcept] = []
    for term, definition in TECH_TERMS.items():
        if term in lower:
            name = " ".join(part.capitalize() for part in term.split())
            concepts.append(
                GeneratedConcept(
                    name=name,
                    definition=definition,
                    category="cloud-computing" if term in {"cloud computing", "serverless", "container", "kubernetes", "object storage"} else "general",
                    evidence=f"The paper text mentions {name} as part of its technical context.",
                    importance=3,
                )
            )
    if not concepts:
        for keyword in _extract_keywords(text, 5):
            concepts.append(
                GeneratedConcept(
                    name=keyword.replace("-", " ").title(),
                    definition=f"A key term frequently appearing in this paper: {keyword}.",
                    category="auto-extracted",
                    evidence="Extracted from frequent technical terms in the paper text.",
                    importance=1,
                )
            )
    return concepts[:10]


def generate_note(title: str, authors: str, year: int | None, abstract: str, full_text: str) -> GeneratedNote:
    source_text = "\n".join(part for part in [abstract, full_text] if part).strip()
    sents = _sentences(source_text, 10)
    concepts = _extract_concepts(source_text)
    concept_links = ", ".join(f"[[{concept.name}]]" for concept in concepts[:6]) or "暂无"

    summary = sents[0] if sents else "当前论文文本较少，系统生成了占位摘要。"
    contribution = "\n".join(f"- {sent}" for sent in sents[1:4]) or "- 论文主要贡献需要结合更多正文进一步确认。"
    method = "\n".join(f"- {sent}" for sent in sents[4:7]) or "- 系统未能从当前文本中稳定抽取方法细节。"
    experiments = "\n".join(f"- {sent}" for sent in sents[7:9]) or "- 当前 MVP 未进行完整实验表格解析。"
    limitations = "- 本系统 MVP 使用规则和模板生成笔记，后续可接入真实 LLM 提升准确性。"

    markdown = f"""# {title}

## 1. 基本信息

- Authors: {authors or "Unknown"}
- Year: {year or "Unknown"}
- Concepts: {concept_links}

## 2. 一句话总结

{summary}

## 3. 核心贡献

{contribution}

## 4. 方法解析

{method}

## 5. 实验与结果

{experiments}

## 6. 相关概念

{chr(10).join(f"- [[{c.name}]]: {c.definition}" for c in concepts)}

## 7. 局限性

{limitations}

## 8. 推荐追问

- 这篇论文解决了什么问题？
- 这篇论文的方法有什么创新？
- 这篇论文和已有方法相比有什么优势？
"""

    return GeneratedNote(
        summary=summary,
        contribution=contribution,
        method=method,
        experiments=experiments,
        limitations=limitations,
        markdown=markdown,
        concepts=concepts,
        questions=[
            "这篇论文解决了什么问题？",
            "这篇论文的方法有什么创新？",
            "这篇论文有哪些局限性？",
        ],
    )
