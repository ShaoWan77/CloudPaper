from app.services.deepseek_service import answer_paper_question

def answer_question(title: str, note: str, full_text: str, concepts: str, question: str) -> tuple[str, str]:
    context = f"论文标题: {title}\n\n论文笔记:\n{note}\n\n相关概念:\n{concepts}\n\n论文正文片段:\n{full_text[:4000]}"
    llm_answer = answer_paper_question(title, note, full_text, concepts, question)
    if llm_answer:
        return llm_answer, context


    if any(key in question for key in ["贡献", "创新", "contribution", "innovation"]):
        marker = "## 3. 核心贡献"
    elif any(key in question for key in ["方法", "method", "模型"]):
        marker = "## 4. 方法解析"
    elif any(key in question for key in ["实验", "结果", "experiment", "result"]):
        marker = "## 5. 实验与结果"
    elif any(key in question for key in ["局限", "不足", "limitation"]):
        marker = "## 7. 局限性"
    else:
        marker = "## 2. 一句话总结"

    answer = ""
    if marker in note:
        section = note.split(marker, 1)[1]
        next_parts = section.split("\n## ", 1)
        answer = next_parts[0].strip()

    if not answer:
        answer = "当前论文内容中没有足够信息支持精确回答。建议补充完整 PDF 或接入 LLM/RAG 服务。"
    else:
        answer = f"基于《{title}》的论文笔记，回答如下：\n\n{answer}"

    return answer, context
