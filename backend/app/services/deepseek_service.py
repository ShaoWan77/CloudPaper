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

    system_prompt = """你是 CloudPaper 系统中的论文精读 Agent。你要参考专业 paper reading 工作流生成“完整解析”级别笔记，而不是短摘要。
必须严格基于用户提供的论文内容，不要编造实验数字、公式编号、图表标题或代码链接。输出必须是合法 JSON，不要输出 Markdown 代码围栏。"""
    user_prompt = f"""请完整阅读下面论文内容，生成详尽中文论文笔记、概念库节点和图谱关系。

论文元信息：
- title: {title}
- authors: {authors or 'Unknown'}
- year: {year or 'Unknown'}
- abstract: {abstract or ''}

论文正文节选（可能包含 PDF 抽取文本；若图表/公式抽取不完整，请明确说明）：
{full_text[:65000]}

输出必须是一个 JSON 对象，格式如下：
{{
  "note": {{
    "title": "...",
    "summary": "一句话总结，不超过80字",
    "contributions": ["贡献1", "贡献2", "贡献3"],
    "method": "方法详解摘要",
    "experiments": "实验和结果摘要",
    "limitations": "局限性摘要",
    "future_work": "潜在改进方向",
    "markdown": "完整 Markdown 笔记"
  }},
  "concepts": [
    {{"name": "概念名", "definition": "定义", "category": "分类", "evidence": "论文中的依据摘要", "importance": 1}}
  ],
  "relations": [
    {{"source": "paper", "source_type": "paper", "target": "概念名", "target_type": "concept", "relation": "mentions", "weight": 0.8}}
  ],
  "qa_seed_questions": ["可追问问题1", "可追问问题2"]
}}

Markdown 笔记必须尽量完整，按以下结构写，不要自行简化：

# 论文笔记：{title}

## 元信息
- 标题
- 作者
- 年份/来源
- arXiv ID/链接（如能从内容判断）
- 代码/项目主页（仅在论文内容明确出现时填写，否则写“未在当前文本中发现”）

## 一句话总结
> 用一句话概括核心贡献。

## 核心贡献
至少 3 条；每条包含“做了什么 + 为什么重要 + 相比已有方法的差异”。

## 问题背景
### 要解决的问题
### 现有方法的局限
### 本文动机

## 方法详解
### 总体思路
### 模型/系统架构
用结构化列表描述输入、Backbone/核心模块、训练目标、输出。
### 核心模块
逐个模块解释设计动机、实现方式、输入输出、与其他模块的关系。
### 训练/推理流程
分步骤说明训练和推理过程。

## 关键公式
尽可能列出论文中出现的重要公式。每个公式必须包含：
- 公式名称，格式可使用 [[概念|公式用途]]
- LaTeX 公式块，$$ 前后留空行
- 含义
- 符号说明
如果 PDF 文本未能可靠抽取公式，请写“当前 PDF 文本未可靠抽取公式”，不要编造。

## 关键图表
尽可能列出论文中的 Figure/Table。每个图表包含：
- Figure/Table 编号或标题
- 图表说明
- 关键发现
如果当前文本没有图片 URL，不要伪造图片链接；用文字说明图表内容或说明未能抽取。

## 实验
### 数据集
### Baseline/对比方法
### 主要指标
### 主要结果
### 消融实验
### 定性结果
没有可靠信息时要明确写“当前文本未提供/未可靠抽取”。

## 批判性思考
### 优点
### 局限性
### 潜在改进方向
### 可复现性评估
用 checklist 形式列：代码是否开源、数据集是否明确、训练细节是否完整等。

## 相关概念
正文中首次出现的重要技术术语要用 [[概念名]] 内联标记；结尾再列概念清单。

## 速查卡片
用 4-6 个 bullet 总结核心、方法、结果、局限、适合追问的问题。

质量要求：
1. 用中文写，信息密度要高，不能只有短摘要。
2. 概念名称短而稳定，优先用通用英文术语或业界常用中文名；同一概念不要产生多个变体。
3. concepts 至少给出 6 个，最多 15 个；必须覆盖方法、任务、数据/系统、评价指标中的关键概念。
4. Markdown 中相关概念用 [[概念名]] 风格标记。
5. 不要编造论文没有的信息；缺失内容要显式标注。
6. 公式、图、表如果无法从当前 PDF 文本可靠抽取，也要保留对应章节并说明原因。
"""
    async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
        response = await client.post(
            f"{DEEPSEEK_BASE_URL.rstrip('/')}/chat/completions",
            headers=_headers(),
            json=_chat_payload(system_prompt, user_prompt, max_tokens=12000),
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
