import io
import json
import os
import tempfile
import unittest
from unittest import mock

import interview_agent
import llm_engine
import main
import questions
import report_generator


class TestQuestions(unittest.TestCase):
    def test_questions_schema_and_topics(self):
        self.assertGreater(len(questions.questions), 0)
        for item in questions.questions:
            self.assertIn("topic", item)
            self.assertIn("question", item)
            self.assertTrue(item["topic"].strip())
            self.assertTrue(item["question"].strip())
        topics = questions.get_available_topics()
        self.assertIn("Python", topics)
        self.assertIn("AI Agent", topics)

    def test_generate_question_success_and_error(self):
        with mock.patch("questions.ask_llm", return_value='"What is a decorator in Python?"'):
            q = questions.generate_question("Python", ["Old question"])
            self.assertEqual(q, "What is a decorator in Python?")

        with mock.patch(
            "questions.ask_llm", side_effect=llm_engine.LLMConnectionError("offline")
        ):
            self.assertIsNone(questions.generate_question("Python", []))

    def test_question_stream_seed_and_ai(self):
        seed_only = list(questions.question_stream(topic="Python", include_ai_generated=False))
        self.assertEqual(len(seed_only), 1)
        self.assertEqual(seed_only[0]["topic"], "Python")

        with mock.patch("questions.ask_llm", return_value="Generated OOP question?"):
            stream = questions.question_stream(topic="OOP", include_ai_generated=True)
            first = next(stream)
            second = next(stream)
            self.assertEqual(first["topic"], "OOP")
            self.assertEqual(second["question"], "Generated OOP question?")


class TestLlmEngine(unittest.TestCase):
    def test_ask_llm_success_and_json_mode(self):
        fake_resp = mock.Mock()
        fake_resp.json.return_value = {"response": '  {"score": 8}  '}
        with mock.patch("llm_engine.requests.post", return_value=fake_resp) as m_post:
            res = llm_engine.ask_llm("Evaluate this", json_mode=True)
            self.assertEqual(res, '{"score": 8}')
            sent_payload = m_post.call_args.kwargs["json"]
            self.assertEqual(sent_payload["format"], "json")
            self.assertEqual(m_post.call_args.kwargs["timeout"], 120)

    def test_extract_json_object_variants(self):
        self.assertEqual(llm_engine.extract_json_object('{"score": 7}'), {"score": 7})
        self.assertEqual(
            llm_engine.extract_json_object('```json\n{"score": 9}\n```'),
            {"score": 9},
        )
        self.assertEqual(
            llm_engine.extract_json_object('Here is JSON: {"score": 6} Thanks!'),
            {"score": 6},
        )
        with self.assertRaises(llm_engine.LLMResponseFormatError):
            llm_engine.extract_json_object("Not JSON at all")

    def test_ask_llm_connection_error_and_health(self):
        with mock.patch(
            "llm_engine.requests.post", side_effect=llm_engine.requests.Timeout("timed out")
        ):
            with self.assertRaises(llm_engine.LLMConnectionError) as ctx:
                llm_engine.ask_llm("Evaluate this")
            self.assertIn("timed out", str(ctx.exception))

        with mock.patch(
            "llm_engine.requests.get",
            side_effect=llm_engine.requests.ConnectionError("refused"),
        ):
            ok, msg = llm_engine.check_ollama_health()
            self.assertFalse(ok)
            self.assertIn("refused", msg)


class TestMockInterviewAgent(unittest.TestCase):
    def test_strong_answer_no_followup_and_final_report(self):
        agent = interview_agent.MockInterviewAgent("Atharva")
        eval_json = {
            "score": 9,
            "strengths": ["Clear mutability explanation"],
            "weaknesses": ["Could mention hashability"],
            "missing_points": ["Tuple hashability"],
            "ideal_answer": "Lists are mutable, tuples are immutable, sets store unique items.",
            "needs_followup": False,
            "followup_question": "",
        }
        summary_json = {
            "executive_summary": "Strong technical foundation.",
            "overall_strengths": ["Clear explanations"],
            "overall_weaknesses": ["Minor depth gaps"],
            "study_recommendations": ["Review hashability rules"],
        }
        with mock.patch(
            "interview_agent.ask_llm_json", side_effect=[eval_json, summary_json]
        ):
            res = agent.evaluate_answer("Python", "Q1", "A1")
            self.assertEqual(res["score"], 9.0)
            self.assertFalse(res["needs_followup"])
            self.assertEqual(res["strengths"], ["Clear mutability explanation"])

            data = agent.generate_final_report_data()
            self.assertEqual(data["final_score"], 9.0)
            self.assertEqual(data["performance_band"], "Excellent")
            self.assertEqual(data["overall_strengths"], ["Clear explanations"])
            self.assertEqual(data["overall_weaknesses"], ["Minor depth gaps"])

            rep = agent.format_final_report(data)
            self.assertEqual(rep.count("AI MOCK INTERVIEW - FINAL REPORT"), 1)
            self.assertIn("Final Score: 9.0/10 (Excellent)", rep)
            self.assertIn("STRENGTHS & WEAKNESSES SUMMARY", rep)

    def test_weak_answer_triggers_adaptive_followup(self):
        agent = interview_agent.MockInterviewAgent("Atharva")
        weak_eval = {
            "score": 4,
            "strengths": ["Mentioned lists"],
            "weaknesses": ["Omitted tuple immutability and set uniqueness"],
            "missing_points": ["Immutability", "Hashing"],
            "ideal_answer": "Lists are mutable; tuples immutable; sets unique.",
            "needs_followup": True,
            "followup_question": "Why can tuples be dictionary keys while lists cannot?",
        }
        followup_eval = {
            "score": 7,
            "strengths": ["Explained hashability correctly"],
            "weaknesses": [],
            "missing_points": [],
            "ideal_answer": "Hashable objects have fixed hashes.",
            "needs_followup": True,  # Should be suppressed on follow-up responses
            "followup_question": "Ignored nested followup",
        }
        with mock.patch(
            "interview_agent.ask_llm_json", side_effect=[weak_eval, followup_eval]
        ):
            r1 = agent.evaluate_answer("Python", "Compare list, tuple, set", "Lists hold items.")
            self.assertTrue(r1["needs_followup"])
            self.assertIn("dictionary keys", r1["followup_question"])

            r2 = agent.evaluate_answer(
                "Python",
                r1["followup_question"],
                "Tuples are immutable and hashable.",
                is_followup=True,
                parent_question="Compare list, tuple, set",
            )
            self.assertFalse(r2["needs_followup"])
            self.assertEqual(r2["score"], 7.0)
            self.assertEqual(len(agent.history), 2)

    def test_weak_answer_generates_fallback_followup_when_omitted(self):
        agent = interview_agent.MockInterviewAgent("Atharva")
        weak_eval = {
            "score": 3,
            "strengths": [],
            "weaknesses": ["Very vague answer"],
            "missing_points": [],
            "ideal_answer": "Detailed answer.",
            "needs_followup": False,
            "followup_question": "",
        }
        with mock.patch("interview_agent.ask_llm_json", return_value=weak_eval):
            with mock.patch(
                "interview_agent.ask_llm",
                return_value="Can you explain what happens during backpropagation?",
            ):
                res = agent.evaluate_answer("Deep Learning", "Role of activation?", "Idk")
                self.assertTrue(res["needs_followup"])
                self.assertIn("backpropagation", res["followup_question"])

    def test_agent_empty_and_connection_error_fallbacks(self):
        agent = interview_agent.MockInterviewAgent("Atharva")
        empty_rep = agent.generate_final_report()
        self.assertIn("No questions were answered during this session.", empty_rep)

        with mock.patch(
            "llm_engine.requests.post",
            side_effect=llm_engine.requests.ConnectionError("Connection refused"),
        ):
            res = agent.evaluate_answer("Python", "Q?", "Ans")
            self.assertTrue(res["evaluation_failed"])
            self.assertIn("LLM CONNECTION ERROR", res["formatted_text"])
            rep = agent.generate_final_report()
            self.assertIn("Evaluation unavailable (LLM connection/format failed).", rep)


class TestReportGenerator(unittest.TestCase):
    def test_saves_standard_and_pdf_reports(self):
        sample_data = {
            "student_name": "Atharva <Test> & Co",
            "timestamp": "2026-12-17 20:30:00",
            "total_questions": 2,
            "followup_count": 1,
            "final_score": 7.5,
            "performance_band": "Strong",
            "topic_scores": {"Python": 7.5},
            "executive_summary": "Good fundamentals & clear <thinking>.",
            "overall_strengths": ["Clear syntax knowledge"],
            "overall_weaknesses": ["Needs more depth on hashing"],
            "study_recommendations": ["Practice data structure trade-offs"],
            "history": [
                {
                    "topic": "Python",
                    "question": "Explain list vs tuple",
                    "answer": "List is mutable",
                    "is_followup": False,
                    "score": 5.0,
                    "strengths": ["Mentioned mutability"],
                    "weaknesses": ["Missed tuple details"],
                    "missing_points": [],
                    "ideal_answer": "Lists are mutable; tuples are immutable.",
                    "evaluation_failed": False,
                },
                {
                    "topic": "Python",
                    "question": "Why are tuples hashable?",
                    "answer": "Because they are immutable",
                    "is_followup": True,
                    "score": 10.0,
                    "strengths": ["Accurate"],
                    "weaknesses": [],
                    "missing_points": [],
                    "ideal_answer": "Immutable contents allow consistent hash.",
                    "evaluation_failed": False,
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            txt_path = report_generator.save_report(
                "Atharva Mapari", "Sample Interview Report", output_dir=tmp
            )
            self.assertTrue(os.path.isfile(txt_path))
            self.assertTrue(txt_path.endswith(".txt"))

            pdf_path = report_generator.save_pdf_report(
                "Atharva Mapari", sample_data, output_dir=tmp
            )
            self.assertTrue(os.path.isfile(pdf_path))
            self.assertTrue(pdf_path.endswith(".pdf"))
            with open(pdf_path, "rb") as f:
                pdf_header = f.read(5)
            self.assertEqual(pdf_header, b"%PDF-")

    def test_sanitizes_names_and_handles_collisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            for raw in ("   ", "!@#$%", "---", "_-_", None):
                p = report_generator.save_report(raw, "Fallback", output_dir=tmp)
                self.assertTrue(os.path.basename(p).startswith("Student_interview_report_"))

            p_trav = report_generator.save_report(
                "../../bad:name*", "Traversal", output_dir=tmp
            )
            self.assertEqual(os.path.dirname(os.path.abspath(p_trav)), os.path.abspath(tmp))
            self.assertNotIn("..", os.path.basename(p_trav))

            long_name = "A" * 120
            p_long = report_generator.save_report(long_name, "Long", output_dir=tmp)
            prefix = os.path.basename(p_long).split("_interview_report_")[0]
            self.assertEqual(len(prefix), 50)

            p1 = report_generator.save_report("User", "First", output_dir=tmp)
            p2 = report_generator.save_report("User", "Second", output_dir=tmp)
            self.assertNotEqual(p1, p2)
            with open(p1, encoding="utf-8") as f1, open(p2, encoding="utf-8") as f2:
                self.assertEqual(f1.read(), "First")
                self.assertEqual(f2.read(), "Second")


class TestMainCli(unittest.TestCase):
    def test_main_full_interview_with_followup_and_stop(self):
        weak_eval = {
            "score": 4,
            "strengths": ["Attempted answer"],
            "weaknesses": ["Too brief"],
            "missing_points": ["Details"],
            "ideal_answer": "Ideal.",
            "needs_followup": True,
            "followup_question": "Can you give an example?",
        }
        followup_eval = {
            "score": 8,
            "strengths": ["Good example"],
            "weaknesses": [],
            "missing_points": [],
            "ideal_answer": "Ideal.",
            "needs_followup": False,
            "followup_question": "",
        }
        summary = {
            "executive_summary": "Improved on follow-up.",
            "overall_strengths": ["Good examples"],
            "overall_weaknesses": ["Initial brevity"],
            "study_recommendations": ["Give examples upfront"],
        }
        with mock.patch(
            "interview_agent.ask_llm_json",
            side_effect=[weak_eval, followup_eval, summary],
        ):
            with tempfile.TemporaryDirectory() as tmp:
                orig_txt = report_generator.save_report
                orig_pdf = report_generator.save_pdf_report
                with mock.patch(
                    "main.save_report",
                    side_effect=lambda n, r: orig_txt(n, r, output_dir=tmp),
                ), mock.patch(
                    "main.save_pdf_report",
                    side_effect=lambda n, d: orig_pdf(n, d, output_dir=tmp),
                ):
                    with mock.patch(
                        "builtins.input",
                        side_effect=["   ", "1", "", "Here is an example", "no"],
                    ):
                        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                            main.main()
                            text = out.getvalue()
                self.assertIn("Adaptive Follow-up Question", text)
                self.assertIn("Final Score: 6.0/10", text)
                files = os.listdir(tmp)
                self.assertEqual(len(files), 2)  # 1 .txt + 1 .pdf

    def test_main_topic_wise_and_invalid_inputs_then_exit(self):
        with mock.patch(
            "builtins.input", side_effect=["Atharva", "99", "2", "abc", "2", "999", "3"]
        ):
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                main.main()
                text = out.getvalue()
        self.assertIn("Invalid choice", text)
        self.assertIn("Invalid input", text)
        self.assertIn("Invalid topic number", text)
        self.assertIn("Thank you for using AI Mock Interview Agent.", text)


class TestStreamlitApp(unittest.TestCase):
    def test_streamlit_apptest_full_flow_with_followup_and_report(self):
        from streamlit.testing.v1 import AppTest

        weak_eval = {
            "score": 4,
            "strengths": ["Basic awareness"],
            "weaknesses": ["Missing tuple/set comparison"],
            "missing_points": ["Set uniqueness"],
            "ideal_answer": "Lists are mutable; tuples immutable; sets unique.",
            "needs_followup": True,
            "followup_question": "What happens when you add duplicate items to a set?",
        }
        followup_eval = {
            "score": 8,
            "strengths": ["Correctly explained deduplication"],
            "weaknesses": [],
            "missing_points": [],
            "ideal_answer": "Duplicates are ignored.",
            "needs_followup": False,
            "followup_question": "",
        }
        summary_json = {
            "executive_summary": "Recovered well on the follow-up probe.",
            "overall_strengths": ["Good set knowledge"],
            "overall_weaknesses": ["Initial answer lacked detail"],
            "study_recommendations": ["Cover all parts of comparison questions"],
        }

        with mock.patch("llm_engine.check_ollama_health", return_value=(True, "Connected")), mock.patch(
            "interview_agent.ask_llm_json",
            side_effect=[weak_eval, followup_eval, summary_json],
        ):
            at = AppTest.from_file("app.py", default_timeout=10)
            at.run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["stage"], "setup")

            # Click "Start Interview Now"
            at.button(key=None)
            start_btn = [b for b in at.button if "Start Interview Now" in b.label][0]
            start_btn.click().run()
            self.assertEqual(at.session_state["stage"], "interview")

            # Submit weak answer -> triggers adaptive follow-up
            at.text_area[0].set_value("A list stores values.").run()
            submit_btn = [b for b in at.button if "Submit Answer" in b.label][0]
            submit_btn.click().run()
            self.assertTrue(at.session_state["is_followup"])
            self.assertIn("duplicate items", at.session_state["current_item"]["question"])

            # Submit follow-up answer -> advances to next question
            at.text_area[0].set_value("Sets automatically ignore duplicate elements.").run()
            submit_btn = [b for b in at.button if "Submit Answer" in b.label][0]
            submit_btn.click().run()
            self.assertFalse(at.session_state["is_followup"])

            # Finish & view final report
            finish_btn = [b for b in at.button if "Finish & Report" in b.label][0]
            finish_btn.click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["stage"], "report")
            self.assertEqual(at.session_state["report_data"]["final_score"], 6.0)
            self.assertTrue(at.session_state["pdf_bytes"].startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
