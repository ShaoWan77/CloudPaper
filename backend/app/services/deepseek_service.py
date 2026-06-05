from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, DEEPSEEK_MODEL, DEEPSEEK_TIMEOUT
from app.services.note_generator import GeneratedConcept, GeneratedNote


class DeepSeekNotConfigured(RuntimeError):
    pass


def is_deepseek_enabled() -> bool:
    return bool(DEEPSEEK_API_KEY)


def _headers() -> Dict[str, str]:
    if not DEEPSEEK_API_KEY:
        raise DeepSeekNotConfigured("DEEPSEEK_API_KEY is not configured")
    return {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }


def _chat_payload(system_prompt: str, user_prompt: str, max_tokens: int = 6000) -> Dict[str, Any]:
    return {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
        "stream": False,
    }


def _extract_content(response_json: Dict[str, Any]) -> str:
    choices = response_json.get("choices") or []
    if not choices:
        raise ValueError("DeepSeek response has no choices")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if not content:
        raise ValueError("DeepSeek response has empty content")
    return content


def _extract_json(content: str) -> Dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _concepts_from_json(items: List[Dict[str, Any]]) -> List[GeneratedConcept]:
    concepts: List[GeneratedConcept] = []
    for item in items[:15]:
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        concepts.append(
            GeneratedConcept(
                name=name[:100],
                definition=str(item.get("definition") or "").strip()[:1000],
                category=str(item.get("category") or "general").strip()[:80],
                evidence=str(item.get("evidence") or "").strip()[:1000],
                importance=int(item.get("importance") or 1),
            )
        )
    return concepts


def _note_from_json(data: Dict[str, Any], title: str) -> GeneratedNote:
    note = data.get("note") or {}
    concepts = _concepts_from_json(data.get("concepts") or [])
    markdown = str(note.get("markdown") or "").strip()
    if not markdown:
        markdown = f"# {title}\n\n{str(note.get('summary') or '').strip()}"
    return GeneratedNote(
        summary=str(note.get("summary") or "").strip(),
        contribution="\n".join(f"- {x}" for x in note.get("contributions", []) if x)
        or str(note.get("contribution") or "").strip(),
        method=str(note.get("method") or "").strip(),
        experiments=str(note.get("experiments") or "").strip(),
        limitations=str(note.get("limitations") or "").strip(),
        markdown=markdown,
        concepts=concepts,
        questions=[str(x) for x in data.get("qa_seed_questions", []) if x][:8],
    )


async def generate_paper_note(
    title: str,
    authors: str,
    year: Optional[int],
    abstract: str,
    full_text: str,
) -> Optional[GeneratedNote]:
    if not is_deepseek_enabled():
        return None

    system_prompt = """你是 CloudPaper 系统中的论文解析 Agent，负责把学术论文转换为结构化论文笔记、概念库节点和图谱关系。
请严格基于用户提供的论文内容回答，不要编造。输出必须是合法 JSON，不要输出 Markdown 代码围栏。"""
    user_prompt = f"""请阅读下面论文并输出 JSON：

论文元信息：
- title: {title}
- authors: {authors or 'Unknown'}
- year: {year or 'Unknown'}
- abstract: {abstract or ''}

论文正文节选：
{full_text[:45000]}

输出 JSON 格式：
{{
  "note": {{
    "title": "...",
    "summary": "一句话总结",
    "contributions": ["贡献1", "贡献2"],
    "method": "方法解析，适合论文详情页展示",
    "experiments": "实验和结果总结",
    "limitations": "局限性",
    "future_work": "未来工作",
    "markdown": "完整 Markdown 笔记，包含基本信息、一句话总结、核心贡献、方法解析、实验与结果、相关概念、局限性、推荐追问"
  }},
  "concepts": [
    {{"name": "概念名", "definition": "定义", "category": "分类", "evidence": "论文中的依据摘要", "importance": 1}}
  ],
  "relations": [
    {{"source": "paper", "source_type": "paper", "target": "概念名", "target_type": "concept", "relation": "mentions", "weight": 0.8}}
  ],
  "qa_seed_questions": ["可追问问题1", "可追问问题2"]
}}

要求：
1. 用中文写笔记。
2. 概念名称短而稳定，适合成为知识库节点。
3. Markdown 中相关概念用 [[概念名]] 风格标记。
4. 如果论文内容不足，请在 limitations 中说明。
"""
    async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
        response = await client.post(
            f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
            headers=_headers(),
            json=_chat_payload(system_prompt, user_prompt),
        )
        response.raise_for_status()
    data = _extract_json(_extract_content(response.json()))
    return _note_from_json(data, title)


def answer_paper_question(title: str, note: str, full_text: str, concepts: str, question: str) -> Optional[str]:
    if not is_deepseek_enabled():
        return None

    system_prompt = """你是 CloudPaper 的论文问答助手。你只能基于给定论文正文、笔记和概念解释回答。
如果上下文不足，请明确说明不能从当前论文内容中得到可靠答案。不要编造。"""
    user_prompt = f"""用户正在阅读论文《{title}》。

论文笔记：
{note[:18000]}

相关概念：
{concepts[:6000]}

论文正文片段：
{full_text[:22000]}

用户问题：
{question}

请用中文回答，结构清晰，必要时列点。"""
    with httpx.Client(timeout=DEEPSEEK_TIMEOUT) as client:
        response = client.post(
            f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
            headers=_headers(),
            json=_chat_payload(system_prompt, user_prompt, max_tokens=3000),
        )
        response.raise_for_status()
    return _extract_content(response.json()).strip()
