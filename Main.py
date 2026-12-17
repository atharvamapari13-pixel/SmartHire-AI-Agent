from questions import questions
from interviewegent import MockInterviewAgent
from Reportgenerator import save_report

def print_header():
    """
    Function name : print_header
    """
    print("="*70)
    print("   Marvellous Infosystems")
    print("   AI Mock Interview Agent")
    print("   Text Based Version")
    print("   Author : Atharva Mapari")
    print("   Date : 10/11/2026")
    print("="*70)

def show_menu():
    """
    Function Name: Show_Menu
    Description : Display interview mode options to the user
    """

    print("\n Select Interview mode")
    print("1. Start Full Interview")
    print("2. Start Topic-wise Interview")
    print("3. Exit")

def get_available_topics():
    """
    Function Name : get_available_topics
    Description : Extracts unique topics from the quetions bank
    Return Value : List of available topics
    """
    topics = []

    for item in questions:
        if item["topic"] not in topics:
            topics.append(item["topic"])
    return topics

def start_interview(agent,selected_quetions):
    """
    Function Name : start_interview
    Description : Conducts the interview by asking selected quetions
    Parameters :
    Agent : Objet of MockInterviwAgent Class
    selected_quetions : list of quetions selected for interview
    """
    # Ask the quetions
    for index , item in enumerate(selected_quetions,start=1):
        topic = item["topic"]
        question = item["question"]
        print("\n" + "="*70)
        print(f"Quetions {index}")
        print("Topics :",topic)
        print("Question :",question)
        print("="*70)

        answer = input("\n Enter Your answer:\n")

        if answer.strip() == "":
            answer = "Student did not provide any answer"
        print("\n Evaluating your answer using LLM...")
        print("Please wait while AI Interview Agent is Analyzing your response")
        evalution = agent.evaluate_answer(topic,question,answer)

        print("\n Evaluating your answer using LLM...")
        print("Please wait while AI Interview Agent is Analyzing your Response")

        evalution = agent.evaluate_answer(topic, question, answer)

        print("\n Evalution Result:")
        print("-"*70)
        print(evalution)
        print("-"*70)

        choice = input("\nDo you want to continue? yes/ no")

        if choice.lower() != "yes":
            break

def main():
    """
    Function Name : main
    Description : Entry point of the AI Mock interview Agent project
    """

    print_header()

    print("")
    print("")
    print("")

    student_name = input("Enter Student name:")

    if student_name.strip() == "":
        student_name = "Student"

    agent = MockInterviewAgent(student_name)

    print("")
    print("")

    while True:
        show_menu()

        choice = input("\n enter your choice:")

        if choice == "1":
            start_interview(agent,questions)

            report = agent.generate_final_report()
            print(report)

            filename = save_report(student_name, report)

            print("")
            print("")
            print("")

            break
        elif choice == "2":
            topics = get_available_topics()

            print("\n Available Topics")

            for index, topic in enumerate(topics, start=1):
                print(f"{index}.{topic}")
            try:
                topic_choice = int(input("\n Select topic number:"))
                if topic_choice < 1 or topic_choice > len(topics):
                    print("\n Invalid topic number. please try again...")
                    continue
                selected_topic = topics[topic_choice-1]
                selected_quetions = []
                for item in questions:
                    if item["topic"] == selected_topic:
                        selected_quetions.append(item)
                print(f"\n you selected topic: {selected_topic}")
                start_interview(agent, selected_quetions)
                report = agent.generate_final_report()
                print(report)

                filename = save_report(student_name,report)

                print(report)

                filename = save_report(student_name, report)

                print("\n Interview completed successfully.")
                print("Final report generated successfully.")
                print("report saved at:",filename)

                break
            except ValueError:
                print("\n Invalid  input. Please enter a valid number.")

        elif choice == "3":
            print("Thank You for using us....")

        else:
            print("\n Invalid choice. Please try again..")

if __name__ == "__main__":
    main()