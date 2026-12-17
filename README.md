# SmartHire AI Agent

A text-based **AI Mock Interview Agent** written in Python. It asks technical interview questions, takes your answers in the terminal, and evaluates them with a **locally hosted Llama 3 model** running through [Ollama](https://ollama.com), so no API key or internet connection is needed once the model is downloaded.

> **Author:** Atharva Mapari · **License:** MIT

---

## Features

- **Two interview modes**
  - **Full interview:** goes through every question in the bank.
  - **Topic-wise interview:** pick a single topic (Python, OOP, Machine Learning, etc.).
- **Local LLM evaluation:** answers are sent to Llama 3 via the Ollama REST API (`localhost:11434`).
- **Interactive CLI:** enter your name, answer each question, get feedback, and choose whether to continue.
- **Final report:** the interview ends with a generated report, saved per student.
- **Clear error guidance:** if Ollama isn't running, the app prints a checklist of what to fix.

## Question Bank

The questions live in `questions.py` as a list of `{"topic", "question"}` dictionaries:

| Topic | Question |
|-------|----------|
| Python | Difference between list, tuple and set |
| OOP | The four pillars of Object-Oriented Programming |
| Machine Learning | Supervised vs. unsupervised learning |
| Deep Learning | Role of activation functions in neural networks |
| Transformer | The self-attention mechanism |
| LLM | What is a Large Language Model? |
| AI_Agent | What is an AI Agent, and how does it differ from a chatbot? |

Adding a new question is as simple as appending another dictionary to the list.

## Project Structure

```
SmartHire-AI-Agent/
├── Main.py              # CLI entry point: menu, interview loop, report flow
├── Llmengine.py         # Ollama / Llama 3 client (ask__llm)
├── questions.py         # Interview question bank
├── interviewegent.py    # MockInterviewAgent class (evaluate_answer, generate_final_report)
├── Reportgenerator.py   # save_report: writes the final report to a file
└── LICENSE              # MIT License
```

## Tech Stack

- **Python 3.10+**
- **Ollama** with the **Llama 3** model
- **requests** library for HTTP calls to the local LLM server

## Getting Started

### 1. Prerequisites

- Python 3.10 or newer
- [Ollama](https://ollama.com/download) installed

### 2. Clone the repository

```bash
git clone https://github.com/atharvamapari13-pixel/SmartHire-AI-Agent.git
cd SmartHire-AI-Agent
```

### 3. Install dependencies

```bash
pip install requests
```

### 4. Download the model and start Ollama

```bash
ollama pull llama3
ollama serve
```

Ollama listens on `http://localhost:11434` by default. Keep it running in a separate terminal.

### 5. Run the app

```bash
python Main.py
```

## Usage

```
Enter Student name: Atharva

 Select Interview mode
1. Start Full Interview
2. Start Topic-wise Interview
3. Exit
```

1. Enter your name.
2. Choose **1** for the full interview or **2** to select a topic.
3. Type your answer to each question. The agent evaluates it with Llama 3 and prints feedback.
4. After each question, type `yes` to continue or anything else to stop.
5. A final report is printed and saved.

## How It Works

```
 questions.py ──▶ Main.py ──▶ MockInterviewAgent ──▶ Llmengine.ask__llm ──▶ Ollama (Llama 3)
                    │                                                              │
                    ▼                                                              ▼
              Reportgenerator.save_report  ◀──────────  evaluation / final report text
```

`Llmengine.py` posts a prompt to `http://localhost:11434/api/generate` with `"model": "llama3"` and `"stream": False`, then returns the model's `response` field.

## Troubleshooting

If you see **LLM CONNECTION ERROR**, check that:

1. Ollama is installed correctly.
2. The `llama3` model has been downloaded (`ollama pull llama3`).
3. The Ollama server is running (`ollama serve`).
4. Port `11434` is available.

## Roadmap

- [ ] Complete the `MockInterviewAgent` class (answer evaluation and final report generation)
- [ ] Implement `save_report` to export reports (e.g., `.txt` / `.pdf`)
- [ ] Expand the question bank (SQL, Data Structures, NLP, System Design)
- [ ] Add scoring and per-topic performance summaries
- [ ] Add a `requirements.txt`
- [ ] Build a web UI (Streamlit)

## License

This project is licensed under the [MIT License](LICENSE).

## Author

**Atharva Mapari**
MCA Student · Applied ML & Software Projects
GitHub: [@atharvamapari13-pixel](https://github.com/atharvamapari13-pixel)
