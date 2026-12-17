from interview_agent import MockInterviewAgent
from questions import get_available_topics, question_stream, questions
from report_generator import save_pdf_report, save_report


def print_header() -> None:
    """Display the application banner."""
    print("=" * 70)
    print("   SmartHire — AI Mock Interview Agent")
    print("   CLI & Adaptive Interview Engine")
    print("   Author : Atharva Mapari")
    print("=" * 70)


def show_menu() -> None:
    """Display interview mode options to the user."""
    print("\nSelect Interview Mode:")
    print("1. Start Full Interview")
    print("2. Start Topic-wise Interview")
    print("3. Exit")


def _prompt_answer(prompt_label: str = "\nEnter your answer:\n") -> str:
    """Read a candidate answer from stdin, substituting a fallback if blank."""
    answer = input(prompt_label)
    return answer if answer.strip() else "Student did not provide any answer"


def _evaluate_and_display(
    agent: MockInterviewAgent,
    topic: str,
    question: str,
    answer: str,
    is_followup: bool = False,
    parent_question: str | None = None,
) -> dict:
    """Evaluate a single response via the agent and print the structured feedback."""
    print("\nEvaluating your answer using LLM...")
    result = agent.evaluate_answer(
        topic=topic,
        question=question,
        answer=answer,
        is_followup=is_followup,
        parent_question=parent_question,
    )
    print("\nEvaluation Result:")
    print("-" * 70)
    print(result["formatted_text"])
    print("-" * 70)
    return result


def start_interview(agent: MockInterviewAgent, selected_questions) -> None:
    """Conduct the interview, including adaptive follow-up questions for weak answers."""
    items = list(selected_questions) if isinstance(selected_questions, (list, tuple)) else selected_questions
    total_label = f" of {len(items)}" if isinstance(items, list) else ""

    for index, item in enumerate(items, start=1):
        topic = item["topic"]
        question = item["question"]

        print("\n" + "=" * 70)
        print(f"Question {index}{total_label}")
        print("Topic    :", topic)
        print("Question :", question)
        print("=" * 70)

        answer = _prompt_answer()
        result = _evaluate_and_display(agent, topic, question, answer)

        if result.get("needs_followup") and result.get("followup_question"):
            followup_q = result["followup_question"]
            print("\n" + "-" * 70)
            print("Adaptive Follow-up Question (digging deeper):")
            print(followup_q)
            print("-" * 70)
            followup_ans = _prompt_answer("\nEnter your follow-up answer:\n")
            _evaluate_and_display(
                agent,
                topic,
                followup_q,
                followup_ans,
                is_followup=True,
                parent_question=question,
            )

        if isinstance(items, list) and index >= len(items):
            break

        choice = input("\nDo you want to continue? (yes/no): ").strip().lower()
        if choice not in ("yes", "y"):
            break


def finalize_interview(agent: MockInterviewAgent, student_name: str) -> None:
    """Generate, print, and save both TXT and PDF final interview reports."""
    report_data = agent.generate_final_report_data()
    report_text = agent.format_final_report(report_data)
    print("\n" + report_text)

    txt_path = save_report(student_name, report_text)
    pdf_path = save_pdf_report(student_name, report_data)
    print("\nInterview completed successfully.")
    print("Text report saved at:", txt_path)
    print("PDF report saved at :", pdf_path)


def main() -> None:
    """Entry point of the SmartHire AI Mock Interview Agent CLI."""
    print_header()

    student_name = input("\nEnter Student name: ").strip() or "Student"
    agent = MockInterviewAgent(student_name)

    while True:
        show_menu()
        choice = input("\nEnter your choice: ").strip()

        if choice == "1":
            if not questions:
                print("\nNo questions available.")
                continue
            start_interview(agent, question_stream(topic=None, include_ai_generated=True))
            finalize_interview(agent, student_name)
            break

        elif choice == "2":
            topics = get_available_topics()
            if not topics:
                print("\nNo topics available.")
                continue

            print("\nAvailable Topics:")
            for index, topic in enumerate(topics, start=1):
                print(f"{index}. {topic}")

            try:
                topic_choice = int(input("\nSelect topic number: ").strip())
            except ValueError:
                print("\nInvalid input. Please enter a valid number.")
                continue

            if topic_choice < 1 or topic_choice > len(topics):
                print("\nInvalid topic number. Please try again...")
                continue

            selected_topic = topics[topic_choice - 1]
            print(f"\nYou selected topic: {selected_topic}")
            start_interview(
                agent,
                question_stream(topic=selected_topic, include_ai_generated=True),
            )
            finalize_interview(agent, student_name)
            break

        elif choice == "3":
            print("Thank you for using AI Mock Interview Agent.")
            break

        else:
            print("\nInvalid choice. Please try again...")


if __name__ == "__main__":
    main()
