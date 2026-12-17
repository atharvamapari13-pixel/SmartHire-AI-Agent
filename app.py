from datetime import datetime
import html
import streamlit as st

from interview_agent import MockInterviewAgent, WEAK_SCORE_THRESHOLD, performance_band
from llm_engine import DEFAULT_OLLAMA_MODEL, DEFAULT_OLLAMA_URL, check_ollama_health
from questions import get_available_topics, question_stream
from report_generator import generate_pdf_report

st.set_page_config(
    page_title="SmartHire — AI Mock Interview Agent",
    page_icon="🎯",
    layout="wide",
)

CUSTOM_CSS = """
<style>
.question-card {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #f8fafc;
    padding: 1.4rem 1.6rem;
    border-radius: 12px;
    border-left: 6px solid #3b82f6;
    margin-bottom: 1rem;
}
.followup-card {
    border-left-color: #f59e0b;
}
.badge {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-right: 0.4rem;
}
.badge-topic {
    background-color: #1d4ed8;
    color: #ffffff;
}
.badge-followup {
    background-color: #d97706;
    color: #ffffff;
}
.question-text {
    font-size: 1.18rem;
    font-weight: 600;
    margin-top: 0.75rem;
    line-height: 1.5;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _init_session_state() -> None:
    """Initialize required Streamlit session state keys."""
    defaults = {
        "stage": "setup",  # "setup" | "interview" | "report"
        "agent": None,
        "q_stream": None,
        "current_item": None,
        "is_followup": False,
        "parent_question": None,
        "last_evaluation": None,
        "report_data": None,
        "report_text": None,
        "pdf_bytes": None,
        "answer_counter": 0,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _start_new_interview(
    student_name: str,
    mode: str,
    selected_topic: str | None,
    include_ai: bool,
    model: str,
    url: str,
    weak_threshold: float,
) -> None:
    """Initialize agent, question stream, and first question."""
    agent = MockInterviewAgent(
        student_name=student_name,
        model=model,
        url=url,
        weak_score_threshold=weak_threshold,
    )
    topic_arg = None if mode == "Full Interview" else selected_topic
    stream = question_stream(
        topic=topic_arg,
        include_ai_generated=include_ai,
        model=model,
        url=url,
    )
    first_item = next(stream, None)

    st.session_state.agent = agent
    st.session_state.q_stream = stream
    st.session_state.current_item = first_item
    st.session_state.is_followup = False
    st.session_state.parent_question = None
    st.session_state.last_evaluation = None
    st.session_state.report_data = None
    st.session_state.report_text = None
    st.session_state.pdf_bytes = None
    st.session_state.answer_counter += 1
    st.session_state.stage = "interview" if first_item else "report"


def _finish_interview() -> None:
    """Compile final report data, text, and PDF bytes for download."""
    agent: MockInterviewAgent = st.session_state.agent
    report_data = agent.generate_final_report_data()
    st.session_state.report_data = report_data
    st.session_state.report_text = agent.format_final_report(report_data)
    st.session_state.pdf_bytes = generate_pdf_report(report_data)
    st.session_state.stage = "report"


def _advance_next_question() -> None:
    """Pull the next question from the stream or finish if exhausted."""
    stream = st.session_state.q_stream
    next_item = next(stream, None) if stream is not None else None
    if next_item is None:
        _finish_interview()
    else:
        st.session_state.current_item = next_item
        st.session_state.is_followup = False
        st.session_state.parent_question = None
        st.session_state.answer_counter += 1


def _render_evaluation_panel(eval_result: dict, title: str = "Latest Evaluation") -> None:
    """Render structured evaluation feedback in two balanced columns."""
    st.subheader(title)
    if eval_result.get("evaluation_failed"):
        st.error(eval_result.get("error_message") or "LLM evaluation failed.")
        return

    score = eval_result.get("score")
    band = performance_band(score)
    c1, c2 = st.columns([1, 3])
    with c1:
        st.metric("Score", f"{score:g} / 10" if score is not None else "N/A", delta=band)
    with c2:
        if eval_result.get("needs_followup"):
            st.warning(
                "Answer scored below threshold — an **adaptive follow-up question** "
                "has been triggered to dig deeper."
            )
        else:
            st.success("Solid response! Ready for the next question.")

    col_s, col_w = st.columns(2)
    with col_s:
        st.markdown("**Strengths**")
        strengths = eval_result.get("strengths") or []
        if strengths:
            for s in strengths:
                st.markdown(f"- ✅ {s}")
        else:
            st.caption("None identified.")
    with col_w:
        st.markdown("**Weaknesses & Missing Points**")
        gaps = (eval_result.get("weaknesses") or []) + (eval_result.get("missing_points") or [])
        if gaps:
            for g in gaps:
                st.markdown(f"- ⚠️ {g}")
        else:
            st.caption("None identified.")

    ideal = (eval_result.get("ideal_answer") or "").strip()
    if ideal:
        with st.expander("View Ideal Answer Summary", expanded=False):
            st.write(ideal)


def main() -> None:
    """Render the SmartHire Streamlit application."""
    _init_session_state()

    with st.sidebar:
        st.title("🎯 SmartHire AI")
        st.caption("Adaptive Technical Mock Interviewer powered by Ollama")

        student_name = st.text_input("Candidate Name", value="Atharva")
        mode = st.radio("Interview Mode", ["Full Interview", "Topic-wise Interview"])

        topics = get_available_topics()
        selected_topic = None
        if mode == "Topic-wise Interview":
            selected_topic = st.selectbox("Select Topic", topics)

        include_ai = st.checkbox("Generate unlimited AI questions", value=True)
        weak_threshold = st.slider(
            "Adaptive Follow-up Threshold (score < X)",
            min_value=2.0,
            max_value=9.0,
            value=float(WEAK_SCORE_THRESHOLD),
            step=0.5,
        )

        with st.expander("Ollama Settings", expanded=False):
            model = st.text_input("Model Name", value=DEFAULT_OLLAMA_MODEL)
            ollama_url = st.text_input("Ollama Endpoint", value=DEFAULT_OLLAMA_URL)

        healthy, health_msg = check_ollama_health(ollama_url)
        if healthy:
            st.success(f"Ollama: Connected ({model})")
        else:
            st.error(f"Ollama offline: {health_msg}")

        if st.button("🚀 Start / Reset Interview", use_container_width=True, type="primary"):
            _start_new_interview(
                student_name=student_name,
                mode=mode,
                selected_topic=selected_topic,
                include_ai=include_ai,
                model=model,
                url=ollama_url,
                weak_threshold=weak_threshold,
            )
            st.rerun()

    st.title("SmartHire — AI Mock Interview Agent")

    if st.session_state.stage == "setup":
        st.markdown(
            "Welcome to **SmartHire**, an adaptive AI technical interviewer running locally via **Ollama**."
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.info("**Structured Scoring**\n\nEvery answer is graded 0–10 via strict JSON.")
        c2.info("**Adaptive Follow-ups**\n\nWeak answers (< 6/10) trigger targeted follow-up probes.")
        c3.info("**Topic Flexibility**\n\nFull mixed interview or focused topic deep-dives.")
        c4.info("**PDF & Text Reports**\n\nDownload polished final scorecards in one click.")

        if st.button("Start Interview Now", type="primary"):
            _start_new_interview(
                student_name=student_name,
                mode=mode,
                selected_topic=selected_topic,
                include_ai=include_ai,
                model=model,
                url=ollama_url,
                weak_threshold=weak_threshold,
            )
            st.rerun()
        return

    agent: MockInterviewAgent = st.session_state.agent

    if st.session_state.stage == "interview":
        scored = [float(e["score"]) for e in agent.history if e.get("score") is not None]
        avg_score = f"{sum(scored) / len(scored):.1f} / 10" if scored else "—"
        followups = sum(1 for e in agent.history if e.get("is_followup"))

        m1, m2, m3 = st.columns(3)
        m1.metric("Responses Evaluated", len(agent.history))
        m2.metric("Adaptive Follow-ups", followups)
        m3.metric("Running Average Score", avg_score)

        current = st.session_state.current_item
        is_followup = st.session_state.is_followup
        card_cls = "question-card followup-card" if is_followup else "question-card"
        q_number = len(agent.history) + 1

        safe_topic = html.escape(str(current["topic"]))
        safe_question = html.escape(str(current["question"]))
        badges = f'<span class="badge badge-topic">{safe_topic}</span>'
        if is_followup:
            badges += '<span class="badge badge-followup">Adaptive Follow-up</span>'

        card_html = (
            f'<div class="{card_cls}">'
            f'{badges}'
            f'<span style="opacity:0.8;font-size:0.85rem;">Question #{q_number}</span>'
            f'<div class="question-text">{safe_question}</div>'
            f"</div>"
        )
        st.markdown(card_html, unsafe_allow_html=True)

        if st.session_state.last_evaluation and is_followup:
            st.warning(
                f"**Previous score was {st.session_state.last_evaluation.get('score')}/10.** "
                "Please answer the follow-up question above to clarify the missing concepts."
            )

        answer_text = st.text_area(
            "Your Answer",
            key=f"answer_box_{st.session_state.answer_counter}",
            height=150,
            placeholder="Type a clear, structured technical answer...",
        )

        b1, b2, b3 = st.columns([2, 1, 1])
        submit_clicked = b1.button("Submit Answer", type="primary", use_container_width=True)
        skip_clicked = b2.button("Skip Question", use_container_width=True)
        finish_clicked = b3.button("Finish & Report", use_container_width=True)

        if submit_clicked:
            clean_ans = answer_text.strip() or "Student did not provide any answer"
            with st.spinner("Evaluating answer with local LLM..."):
                result = agent.evaluate_answer(
                    topic=current["topic"],
                    question=current["question"],
                    answer=clean_ans,
                    is_followup=is_followup,
                    parent_question=st.session_state.parent_question,
                )
            st.session_state.last_evaluation = result

            if result.get("needs_followup") and result.get("followup_question"):
                st.session_state.parent_question = current["question"]
                st.session_state.current_item = {
                    "topic": current["topic"],
                    "question": result["followup_question"],
                }
                st.session_state.is_followup = True
                st.session_state.answer_counter += 1
            else:
                _advance_next_question()
            st.rerun()

        if skip_clicked:
            _advance_next_question()
            st.rerun()

        if finish_clicked:
            with st.spinner("Generating final score & summary..."):
                _finish_interview()
            st.rerun()

        if st.session_state.last_evaluation:
            st.divider()
            _render_evaluation_panel(st.session_state.last_evaluation, title="Previous Answer Evaluation")

        if agent.history:
            st.divider()
            st.subheader("Interview History")
            for idx, item in enumerate(reversed(agent.history), start=1):
                q_idx = len(agent.history) - idx + 1
                tag = " [Follow-up]" if item.get("is_followup") else ""
                s_val = f"{item['score']}/10" if item.get("score") is not None else "N/A"
                with st.expander(f"Q{q_idx} [{item['topic']}]{tag} — {s_val}"):
                    st.write(f"**Q:** {item['question']}")
                    st.write(f"**A:** {item['answer']}")
                    _render_evaluation_panel(item, title="Evaluation Details")

    elif st.session_state.stage == "report":
        if st.session_state.report_data is None:
            with st.spinner("Compiling final interview report..."):
                _finish_interview()

        report_data = st.session_state.report_data
        report_text = st.session_state.report_text
        pdf_bytes = st.session_state.pdf_bytes

        final_score = report_data.get("final_score")
        score_str = f"{final_score} / 10" if final_score is not None else "N/A"

        k1, k2, k3, k4 = st.columns([1, 1.7, 1, 1])
        k1.metric("Final Score", score_str)
        k2.metric("Performance Band", report_data.get("performance_band", "N/A"))
        k3.metric("Total Responses", report_data.get("total_questions", 0))
        k4.metric("Follow-ups Triggered", report_data.get("followup_count", 0))

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dl1, dl2, dl3 = st.columns([2, 2, 1])
        dl1.download_button(
            label="📄 Download PDF Report",
            data=pdf_bytes,
            file_name=f"{report_data['student_name']}_report_{stamp}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
        dl2.download_button(
            label="📝 Download Text Report",
            data=report_text,
            file_name=f"{report_data['student_name']}_report_{stamp}.txt",
            mime="text/plain",
            use_container_width=True,
        )
        if dl3.button("New Session", use_container_width=True):
            st.session_state.stage = "setup"
            st.rerun()

        st.divider()

        if report_data.get("executive_summary"):
            st.subheader("Executive Summary")
            st.info(report_data["executive_summary"])

        topic_scores = report_data.get("topic_scores") or {}
        if topic_scores:
            st.subheader("Score Breakdown by Topic")
            st.bar_chart(topic_scores)

        c_left, c_right = st.columns(2)
        with c_left:
            st.subheader("Overall Strengths")
            strengths = report_data.get("overall_strengths") or []
            if strengths:
                for item in strengths:
                    st.markdown(f"- ✅ {item}")
            else:
                st.caption("No strengths recorded.")

        with c_right:
            st.subheader("Overall Weaknesses & Gaps")
            weaknesses = report_data.get("overall_weaknesses") or []
            if weaknesses:
                for item in weaknesses:
                    st.markdown(f"- ⚠️ {item}")
            else:
                st.caption("No weaknesses recorded.")

        recs = report_data.get("study_recommendations") or []
        if recs:
            st.subheader("Study Recommendations")
            for idx, rec in enumerate(recs, start=1):
                st.markdown(f"{idx}. {rec}")

        st.divider()
        st.subheader("Question-by-Question Breakdown")
        for idx, item in enumerate(report_data.get("history") or [], start=1):
            tag = " [Follow-up]" if item.get("is_followup") else ""
            s_val = f"{item['score']}/10" if item.get("score") is not None else "N/A"
            with st.expander(f"Q{idx} [{item['topic']}]{tag} — Score: {s_val}", expanded=True):
                st.write(f"**Question:** {item['question']}")
                st.write(f"**Candidate Answer:** {item['answer']}")
                _render_evaluation_panel(item, title="Feedback")


if __name__ == "__main__":
    main()
