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


def _sentences(text: str, limit: int = 18) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    items = re.split(r"(?<=[.!?])\s+", cleaned)
    return [item.strip() for item in items if len(item.strip()) > 30][:limit]


def _section_text(text: str, keywords: tuple[str, ...], fallback: list[str], limit: int = 4) -> str:
    lowered = text.lower()
    hits = []
    for sent in _sentences(text, 40):
        low = sent.lower()
        if any(keyword in low for keyword in keywords):
            hits.append(sent)
        if len(hits) >= limit:
            break
    source = hits or fallback[:limit]
    return "\n".join(f"- {sent}" for sent in source) or "- 当前 PDF 文本未提供足够信息。"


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
    sents = _sentences(source_text, 24)
    concepts = _extract_concepts(source_text)
    concept_links = ", ".join(f"[[{concept.name}]]" for concept in concepts[:6]) or "暂无"

    summary = sents[0] if sents else "当前论文文本较少，系统生成了占位摘要。"
    contribution = _section_text(source_text, ("contribution", "propose", "novel", "we present", "we introduce"), sents[1:6], 4)
    method = _section_text(source_text, ("method", "approach", "architecture", "framework", "algorithm", "model"), sents[4:12], 6)
    experiments = _section_text(source_text, ("experiment", "dataset", "baseline", "result", "evaluation", "metric", "ablation"), sents[10:18], 6)
    limitations = _section_text(source_text, ("limitation", "future work", "fail", "however", "challenge"), sents[18:22], 4)

    markdown = f"""# 论文笔记：{title}

## 元信息

- Authors: {authors or "Unknown"}
- Year: {year or "Unknown"}
- Concepts: {concept_links}
- Note Source: 本地规则 fallback 生成；如配置 DeepSeek API，可点击“重新生成”获得更完整精读笔记。

## 一句话总结

{summary}

## 核心贡献

{contribution}

## 问题背景

### 要解决的问题
{_section_text(source_text, ("problem", "challenge", "task", "aim", "goal"), sents[:4], 3)}

### 现有方法的局限
{_section_text(source_text, ("limitation", "existing", "previous", "however", "lack"), sents[2:8], 3)}

### 本文动机
{_section_text(source_text, ("motivation", "therefore", "we propose", "to address"), sents[4:10], 3)}

## 方法详解

### 总体思路

{method}

### 模型/系统架构

- **输入**: 当前 PDF 文本中可识别的论文输入/任务描述需要结合原文进一步核对。
- **核心模块**: {concept_links}
- **输出**: 当前系统根据正文关键词抽取，未进行图像级架构解析。

### 训练/推理流程

{_section_text(source_text, ("train", "training", "inference", "optimization", "loss"), sents[8:16], 4)}

## 关键公式

当前规则 fallback 无法可靠恢复 PDF 中的完整公式编号、上下标和符号约定。若需要完整公式，请配置 LLM 后点击“重新生成”，并结合 PDF 阅读界面对照检查。

## 关键图表

当前规则 fallback 无法可靠提取所有 Figure/Table 图片与表格行列。请在 PDF 阅读模式中查看原文图表；LLM 重新生成会尽量根据 PDF 文本中的图表标题补充说明。

## 实验

### 数据集 / Baseline / 指标 / 结果

{experiments}

## 批判性思考

### 优点
{contribution}

### 局限性

{limitations}

### 潜在改进方向

- 补充更可靠的公式、图表和表格抽取。
- 对照 PDF 原文检查实验数字和符号定义。

### 可复现性评估

- [ ] 代码开源：当前文本未可靠确认
- [ ] 数据集明确：需查看实验章节
- [ ] 训练细节完整：需查看实现细节章节
- [ ] 关键超参数完整：当前规则 fallback 未可靠抽取

## 相关概念

{chr(10).join(f"- [[{c.name}]]: {c.definition}" for c in concepts)}

## 速查卡片

> [!summary] {title}
> - **核心**: {summary}
> - **方法**: {', '.join(c.name for c in concepts[:4]) or '待确认'}
> - **结果**: {experiments.splitlines()[0].replace('- ', '') if experiments else '待确认'}
> - **局限**: 规则 fallback 不能保证公式/图表零遗漏。

## 推荐追问

- 这篇论文解决了什么问题？
- 这篇论文的方法有什么创新？
- 这篇论文和已有方法相比有什么优势？
- 实验设置和 baseline 是否充分？
- 这篇论文有哪些可复现性风险？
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
