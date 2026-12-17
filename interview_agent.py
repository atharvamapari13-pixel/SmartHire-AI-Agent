from datetime import datetime
import re
from typing import Any

from llm_engine import (
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_URL,
    LLMConnectionError,
    LLMResponseFormatError,
    ask_llm,
    ask_llm_json,
)

WEAK_SCORE_THRESHOLD = 6.0


def _normalize_score(value: Any) -> float | None:
    """Parse and clamp a score into [0.0, 10.0], returning None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    else:
        match = re.search(r"-?\d+(?:\.\d+)?", str(value))
        if not match:
            return None
        num = float(match.group(0))
    clamped = max(0.0, min(10.0, num))
    return round(clamped, 1)


def _normalize_list(value: Any) -> list[str]:
    """Normalize a JSON field into a list of non-empty strings."""
    if value is None:
        return []
    if isinstance(value, list):
        items = [str(item).strip() for item in value if str(item).strip()]
    elif isinstance(value, str):
        items = [line.strip("-• ").strip() for line in value.splitlines() if line.strip("-• ").strip()]
    else:
        text = str(value).strip()
        items = [text] if text else []
    return items


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    """Return unique strings while preserving insertion order."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def performance_band(score: float | None) -> str:
    """Map a numeric 0-10 score to a human-readable performance band."""
    if score is None:
        return "Not Evaluated"
    if score >= 8.5:
        return "Excellent"
    if score >= 7.0:
        return "Strong"
    if score >= 5.0:
        return "Developing"
    return "Needs Improvement"


def format_evaluation(result: dict[str, Any]) -> str:
    """Format a structured evaluation dictionary into readable CLI text."""
    if result.get("evaluation_failed"):
        return str(result.get("error_message") or "Evaluation failed.")

    score = result.get("score")
    score_str = f"{score:g}/10" if score is not None else "N/A"
    lines = [f"Score: {score_str} ({performance_band(score)})"]

    strengths = result.get("strengths") or []
    if strengths:
        lines.append("\nStrengths:")
        lines.extend(f"  + {s}" for s in strengths)

    weaknesses = result.get("weaknesses") or []
    if weaknesses:
        lines.append("\nWeaknesses:")
        lines.extend(f"  - {w}" for w in weaknesses)

    missing = result.get("missing_points") or []
    if missing:
        lines.append("\nMissing Points:")
        lines.extend(f"  * {m}" for m in missing)

    ideal = (result.get("ideal_answer") or "").strip()
    if ideal:
        lines.append(f"\nIdeal Answer Summary:\n  {ideal}")

    if result.get("needs_followup") and result.get("followup_question"):
        lines.append(f"\n[Adaptive Follow-up Triggered]: {result['followup_question']}")

    return "\n".join(lines)


class MockInterviewAgent:
    """Conducts structured mock interview evaluations, adaptive follow-ups, and final reports."""

    def __init__(
        self,
        student_name: str,
        model: str = DEFAULT_OLLAMA_MODEL,
        url: str = DEFAULT_OLLAMA_URL,
        weak_score_threshold: float = WEAK_SCORE_THRESHOLD,
    ):
        self.student_name = (student_name or "").strip() or "Student"
        self.model = model
        self.url = url
        self.weak_score_threshold = weak_score_threshold
        self.history: list[dict[str, Any]] = []

    def generate_followup_question(
        self,
        topic: str,
        question: str,
        answer: str,
        weaknesses: list[str],
    ) -> str:
        """Generate a targeted follow-up question to probe gaps in a weak answer."""
        gaps = "; ".join(weaknesses) if weaknesses else "missing depth and concrete details"
        prompt = (
            f"You are a technical interviewer assessing {self.student_name} on '{topic}'.\n"
            f"Original question: {question}\n"
            f"Candidate answer: {answer}\n"
            f"Identified gaps: {gaps}\n\n"
            "Write ONE concise, focused follow-up question that digs deeper into the specific gap.\n"
            "Reply with ONLY the follow-up question text."
        )
        try:
            reply = ask_llm(prompt, model=self.model, url=self.url).strip()
            line = reply.splitlines()[0].strip().strip('"').strip("'") if reply else ""
            if line:
                return line
        except LLMConnectionError:
            pass
        return f"Could you elaborate further on {topic} and give a concrete example addressing: {gaps}?"

    def evaluate_answer(
        self,
        topic: str,
        question: str,
        answer: str,
        is_followup: bool = False,
        parent_question: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate a candidate's answer and return structured JSON-backed results."""
        followup_instruction = (
            '"needs_followup": false, "followup_question": ""'
            if is_followup
            else (
                f'"needs_followup": boolean (true if score < {self.weak_score_threshold:g} or answer lacks depth), '
                '"followup_question": string (one targeted follow-up question if needs_followup is true, else "")'
            )
        )
        prompt = (
            f"You are an experienced technical interviewer evaluating a candidate named {self.student_name}.\n"
            f"Topic: {topic}\n"
            f"Question: {question}\n"
            f"Candidate's Answer: {answer}\n\n"
            "Return ONLY a valid JSON object with these exact keys:\n"
            "{\n"
            '  "score": number from 0 to 10,\n'
            '  "strengths": ["concise strength 1", ...],\n'
            '  "weaknesses": ["concise weakness 1", ...],\n'
            '  "missing_points": ["important omitted concept 1", ...],\n'
            '  "ideal_answer": "concise ideal answer summary",\n'
            f"  {followup_instruction}\n"
            "}\n"
        )

        result: dict[str, Any] = {
            "topic": topic,
            "question": question,
            "answer": answer,
            "is_followup": is_followup,
            "parent_question": parent_question,
            "score": None,
            "strengths": [],
            "weaknesses": [],
            "missing_points": [],
            "ideal_answer": "",
            "needs_followup": False,
            "followup_question": "",
            "evaluation_failed": False,
            "error_message": "",
        }

        try:
            parsed = ask_llm_json(prompt, model=self.model, url=self.url)
            score = _normalize_score(parsed.get("score"))
            if score is None:
                score = 0.0
            strengths = _normalize_list(parsed.get("strengths"))
            weaknesses = _normalize_list(parsed.get("weaknesses"))
            missing_points = _normalize_list(parsed.get("missing_points"))
            ideal_answer = str(parsed.get("ideal_answer") or "").strip()

            needs_followup = False
            followup_question = ""
            if not is_followup and score < self.weak_score_threshold:
                needs_followup = True
                followup_question = str(parsed.get("followup_question") or "").strip()
                if not followup_question:
                    followup_question = self.generate_followup_question(
                        topic, question, answer, weaknesses or missing_points
                    )

            result.update(
                {
                    "score": score,
                    "strengths": strengths,
                    "weaknesses": weaknesses,
                    "missing_points": missing_points,
                    "ideal_answer": ideal_answer,
                    "needs_followup": needs_followup,
                    "followup_question": followup_question,
                }
            )
        except (LLMConnectionError, LLMResponseFormatError) as exc:
            result["evaluation_failed"] = True
            result["error_message"] = str(exc)

        result["formatted_text"] = format_evaluation(result)
        self.history.append(result)
        return result

    def generate_final_report_data(self) -> dict[str, Any]:
        """Compile structured final score, strengths/weaknesses summary, and recommendations."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        scored_entries = [e for e in self.history if e.get("score") is not None]
        scores = [float(e["score"]) for e in scored_entries]
        final_score = round(sum(scores) / len(scores), 1) if scores else None
        followup_count = sum(1 for e in self.history if e.get("is_followup"))

        topic_buckets: dict[str, list[float]] = {}
        raw_strengths: list[str] = []
        raw_weaknesses: list[str] = []
        for entry in self.history:
            if entry.get("score") is not None:
                topic_buckets.setdefault(entry["topic"], []).append(float(entry["score"]))
            raw_strengths.extend(entry.get("strengths") or [])
            raw_weaknesses.extend(entry.get("weaknesses") or [])
            raw_weaknesses.extend(entry.get("missing_points") or [])

        topic_scores = {
            topic: round(sum(vals) / len(vals), 1) for topic, vals in topic_buckets.items()
        }
        aggregated_strengths = _dedupe_preserve_order(raw_strengths)
        aggregated_weaknesses = _dedupe_preserve_order(raw_weaknesses)

        report_data: dict[str, Any] = {
            "student_name": self.student_name,
            "timestamp": timestamp,
            "total_questions": len(self.history),
            "followup_count": followup_count,
            "evaluated_count": len(scored_entries),
            "final_score": final_score,
            "performance_band": performance_band(final_score),
            "topic_scores": topic_scores,
            "overall_strengths": aggregated_strengths[:6],
            "overall_weaknesses": aggregated_weaknesses[:6],
            "study_recommendations": [],
            "executive_summary": "",
            "summary_failed": False,
            "summary_error": "",
            "history": list(self.history),
        }

        if not self.history:
            report_data["executive_summary"] = "No questions were answered during this session."
            return report_data

        if not scored_entries:
            report_data["summary_failed"] = True
            report_data["executive_summary"] = (
                "No answers could be scored because the LLM service was unavailable."
            )
            return report_data

        records_text = "\n".join(
            f"- [{e['topic']}] {'(Follow-up) ' if e.get('is_followup') else ''}"
            f"Q: {e['question']} | Score: {e.get('score')}/10 | "
            f"Strengths: {', '.join(e.get('strengths') or []) or 'None'} | "
            f"Weaknesses: {', '.join(e.get('weaknesses') or []) or 'None'}"
            for e in self.history
        )
        summary_prompt = (
            f"You are a senior technical interviewer summarizing a mock interview for {self.student_name}.\n"
            f"Computed average score: {final_score}/10 across {len(scored_entries)} evaluated responses.\n"
            f"Interview record:\n{records_text}\n\n"
            "Return ONLY a valid JSON object with these exact keys:\n"
            "{\n"
            '  "executive_summary": "2-3 sentence overall performance summary",\n'
            '  "overall_strengths": ["key strength 1", ...],\n'
            '  "overall_weaknesses": ["key weakness 1", ...],\n'
            '  "study_recommendations": ["actionable study recommendation 1", ...]\n'
            "}\n"
        )

        try:
            summary_json = ask_llm_json(summary_prompt, model=self.model, url=self.url)
            llm_strengths = _normalize_list(summary_json.get("overall_strengths"))
            llm_weaknesses = _normalize_list(summary_json.get("overall_weaknesses"))
            llm_recs = _normalize_list(summary_json.get("study_recommendations"))
            exec_summary = str(summary_json.get("executive_summary") or "").strip()

            if llm_strengths:
                report_data["overall_strengths"] = llm_strengths
            if llm_weaknesses:
                report_data["overall_weaknesses"] = llm_weaknesses
            if llm_recs:
                report_data["study_recommendations"] = llm_recs
            if exec_summary:
                report_data["executive_summary"] = exec_summary
        except (LLMConnectionError, LLMResponseFormatError) as exc:
            report_data["summary_failed"] = True
            report_data["summary_error"] = str(exc)
            report_data["executive_summary"] = (
                f"{self.student_name} achieved an average score of {final_score}/10 "
                f"({report_data['performance_band']}). AI executive summary unavailable."
            )

        return report_data

    @staticmethod
    def format_final_report(report_data: dict[str, Any]) -> str:
        """Render structured final report data into formatted plain text."""
        divider = "=" * 70
        final_score = report_data.get("final_score")
        score_display = (
            f"{final_score}/10 ({report_data.get('performance_band')})"
            if final_score is not None
            else "N/A"
        )
        lines = [
            divider,
            "              AI MOCK INTERVIEW - FINAL REPORT",
            divider,
            f"Candidate  : {report_data['student_name']}",
            f"Date       : {report_data['timestamp']}",
            f"Questions  : {report_data['total_questions']} (Follow-ups: {report_data['followup_count']})",
            f"Final Score: {score_display}",
            divider,
        ]

        history = report_data.get("history") or []
        if not history:
            lines.append("\nNo questions were answered during this session.\n")
            return "\n".join(lines)

        for idx, entry in enumerate(history, start=1):
            tag = " [Follow-up]" if entry.get("is_followup") else ""
            lines.append(f"\n--- Question {idx} [{entry['topic']}]{tag} ---")
            lines.append(f"Q: {entry['question']}")
            lines.append(f"A: {entry['answer']}\n")
            if entry.get("evaluation_failed"):
                lines.append("Evaluation: Evaluation unavailable (LLM connection/format failed).")
            else:
                lines.append(format_evaluation(entry))

        lines.extend(
            [
                "",
                divider,
                "                  STRENGTHS & WEAKNESSES SUMMARY",
                divider,
            ]
        )

        if report_data.get("executive_summary"):
            lines.append(f"\nExecutive Summary:\n{report_data['executive_summary']}")

        topic_scores = report_data.get("topic_scores") or {}
        if topic_scores:
            lines.append("\nTopic Scores:")
            for topic, t_score in topic_scores.items():
                lines.append(f"  - {topic}: {t_score}/10")

        strengths = report_data.get("overall_strengths") or []
        lines.append("\nOverall Strengths:")
        if strengths:
            lines.extend(f"  + {s}" for s in strengths)
        else:
            lines.append("  (None recorded)")

        weaknesses = report_data.get("overall_weaknesses") or []
        lines.append("\nOverall Weaknesses:")
        if weaknesses:
            lines.extend(f"  - {w}" for w in weaknesses)
        else:
            lines.append("  (None recorded)")

        recs = report_data.get("study_recommendations") or []
        if recs:
            lines.append("\nStudy Recommendations:")
            for i, rec in enumerate(recs, start=1):
                lines.append(f"  {i}. {rec}")

        lines.append("")
        return "\n".join(lines)

    def generate_final_report(self) -> str:
        """Generate and format the consolidated final interview report."""
        return self.format_final_report(self.generate_final_report_data())
