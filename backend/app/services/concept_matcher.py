from __future__ import annotations

import re
from difflib import SequenceMatcher

from sqlalchemy.orm import Session

from app.models import Concept

STOP_WORDS = {"a", "an", "the", "of", "and", "for", "to", "in", "on", "with"}

KNOWN_ALIASES = {
    "rag": "retrieval augmented generation",
    "retrieval augmented generation": "retrieval augmented generation",
    "retrieval-augmented generation": "retrieval augmented generation",
    "llm": "large language model",
    "llms": "large language model",
    "large language models": "large language model",
    "large language model": "large language model",
    "cnn": "convolutional neural network",
    "cnns": "convolutional neural network",
    "convolutional neural networks": "convolutional neural network",
    "transformers": "transformer",
    "gcn": "graph convolutional network",
    "gnn": "graph neural network",
    "gnns": "graph neural network",
    "rl": "reinforcement learning",
    "rnn": "recurrent neural network",
    "rnns": "recurrent neural network",
}


def normalize_concept_name(name: str) -> str:
    text = (name or "").strip().lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[\-_/]+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    tokens = [token for token in re.split(r"\s+", text) if token and token not in STOP_WORDS]
    normalized = " ".join(tokens)
    return KNOWN_ALIASES.get(normalized, normalized)


def concept_aliases(concept: Concept) -> list[str]:
    aliases = [concept.name]
    if concept.aliases:
        aliases.extend(item.strip() for item in concept.aliases.split("|") if item.strip())
    return aliases


def concept_match_score(new_name: str, concept: Concept) -> float:
    normalized_new = normalize_concept_name(new_name)
    if not normalized_new:
        return 0.0
    best = 0.0
    for alias in concept_aliases(concept):
        normalized_alias = normalize_concept_name(alias)
        if not normalized_alias:
            continue
        if normalized_new == normalized_alias:
            return 1.0
        new_tokens = set(normalized_new.split())
        alias_tokens = set(normalized_alias.split())
        if new_tokens and alias_tokens:
            overlap = len(new_tokens & alias_tokens) / max(len(new_tokens), len(alias_tokens))
            best = max(best, overlap)
        best = max(best, SequenceMatcher(None, normalized_new, normalized_alias).ratio())
    return best


def find_existing_concept(db: Session, name: str, threshold: float = 0.88) -> Concept | None:
    concepts = db.query(Concept).all()
    best: tuple[float, Concept | None] = (0.0, None)
    for concept in concepts:
        score = concept_match_score(name, concept)
        if score > best[0]:
            best = (score, concept)
    if best[1] is not None and best[0] >= threshold:
        return best[1]
    return None


def add_concept_alias(concept: Concept, alias: str) -> None:
    alias = (alias or "").strip()
    if not alias or normalize_concept_name(alias) == normalize_concept_name(concept.name):
        return
    existing_aliases = concept_aliases(concept)
    existing_normalized = {normalize_concept_name(item) for item in existing_aliases}
    if normalize_concept_name(alias) not in existing_normalized:
        aliases = [item.strip() for item in (concept.aliases or "").split("|") if item.strip()]
        aliases.append(alias)
        concept.aliases = "|".join(aliases)
