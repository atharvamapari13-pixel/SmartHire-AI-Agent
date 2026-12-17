import random
from typing import Iterator

from llm_engine import DEFAULT_OLLAMA_MODEL, DEFAULT_OLLAMA_URL, LLMConnectionError, ask_llm

# ---------------------------------------------------------------
# Seed question bank (asked first, before the LLM takes over)
# ---------------------------------------------------------------
questions: list[dict[str, str]] = [
    {
        "topic": "Python",
        "question": "Explain the difference between list, tuple and set in Python.",
    },
    {
        "topic": "OOP",
        "question": "Explain the four pillars of Object-Oriented Programming.",
    },
    {
        "topic": "Machine Learning",
        "question": "What is the difference between supervised learning and unsupervised learning?",
    },
    {
        "topic": "Deep Learning",
        "question": "What is the role of activation functions in neural networks?",
    },
    {
        "topic": "Transformer",
        "question": "Explain the self-attention mechanism in Transformer.",
    },
    {
        "topic": "LLM",
        "question": "What is a Large Language Model?",
    },
    {
        "topic": "AI Agent",
        "question": "What is an AI Agent and how is it different from a chatbot?",
    },
]

# Topics the LLM can generate questions for
TOPICS = [
    "Python",
    "OOP",
    "Data Structures",
    "Algorithms",
    "SQL",
    "Machine Learning",
    "Deep Learning",
    "NLP",
    "Transformer",
    "LLM",
    "AI Agent",
    "Statistics",
    "Software Testing",
    "Git",
]

DIFFICULTIES = ["beginner", "intermediate", "advanced"]


def get_available_topics() -> list[str]:
    """Return unique topics combining the seed bank and LLM-supported topics."""
    seen: list[str] = []
    for item in questions:
        if item["topic"] not in seen:
            seen.append(item["topic"])
    for topic in TOPICS:
        if topic not in seen:
            seen.append(topic)
    return seen


def generate_question(
    topic: str,
    already_asked: list[str],
    model: str = DEFAULT_OLLAMA_MODEL,
    url: str = DEFAULT_OLLAMA_URL,
) -> str | None:
    """
    Ask the local LLM for ONE new interview question.
    Returns the question text, or None if the LLM is unavailable
    or repeated an already-asked question.
    """
    history = "\n".join(f"- {q}" for q in already_asked[-15:]) or "- (none yet)"
    prompt = (
        f"You are a technical interviewer. Write ONE new {random.choice(DIFFICULTIES)} "
        f"level interview question about {topic}.\n"
        f"Do NOT repeat or rephrase any of these questions:\n{history}\n\n"
        "Reply with ONLY the question text. No numbering, no quotes, no answer."
    )
    try:
        reply = ask_llm(prompt, model=model, url=url).strip()
    except LLMConnectionError:
        return None

    if not reply:
        return None

    question = reply.splitlines()[0].strip().strip('"').strip("'")
    if not question or question in already_asked:
        return None
    return question


def question_stream(
    topic: str | None = None,
    include_ai_generated: bool = True,
    model: str = DEFAULT_OLLAMA_MODEL,
    url: str = DEFAULT_OLLAMA_URL,
) -> Iterator[dict[str, str]]:
    """
    Yield {"topic", "question"} dictionaries.
      topic=None   -> seed questions, then random topics (full interview)
      topic="OOP"  -> only that topic (topic-wise interview)
    """
    asked: list[str] = []

    # 1. Seed questions first
    for item in questions:
        if topic is None or item["topic"] == topic:
            asked.append(item["question"])
            yield item

    if not include_ai_generated:
        return

    # 2. Unlimited LLM-generated questions
    failures = 0
    while True:
        current_topic = topic or random.choice(TOPICS)
        question = generate_question(current_topic, asked, model=model, url=url)

        if question is None:
            failures += 1
            if failures >= 3:
                return
            continue

        failures = 0
        asked.append(question)
        yield {"topic": current_topic, "question": question}