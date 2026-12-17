# SmartHire — AI Mock Interview Agent

SmartHire is a local-first, adaptive technical mock interview platform powered by **Ollama (Llama 3)**. It supports both a **Streamlit web interface** and an **interactive CLI**, evaluates answers using **structured JSON scoring (`0–10`)**, triggers **adaptive follow-up questions** when answers are weak, and exports a downloadable **PDF scorecard** and text report.

> **Author:** Atharva Mapari · **License:** MIT

---

## Demo

![SmartHire Demo](docs/demo.gif)

---

## Features

- **Structured JSON Evaluation (`0–10`):** Every answer is graded out of 10 by Llama 3 using Ollama's JSON format mode, returning numeric scores, strengths, weaknesses, missing points, and an ideal answer summary.
- **Adaptive Follow-Up Questions:** When an answer scores below the threshold (default `< 6.0/10`), SmartHire automatically asks a targeted follow-up question to probe the exact conceptual gap before moving on.
- **Dual Interfaces:**
  - **Streamlit Web App (`app.py`):** Modern dashboard with live running score, topic score charts, Ollama health check, and one-click PDF & TXT report downloads.
  - **Terminal CLI (`main.py`):** Menu-driven Full Interview and Topic-wise Interview modes.
- **Unlimited AI Question Stream (`questions.py`):** Starts from a curated seed bank (`Python`, `OOP`, `Machine Learning`, `Deep Learning`, `Transformer`, `LLM`, `AI Agent`) and seamlessly generates non-repeating follow-on questions across 14 technical topics.
- **Downloadable PDF & Text Reports (`report_generator.py`):** Styled ReportLab PDF scorecards containing Final Score, Performance Band, Topic Score Breakdown, Overall Strengths & Weaknesses, Study Recommendations, and Question-by-Question feedback.
- **100% Local & Private:** Runs completely offline against your local Ollama instance (`http://localhost:11434`).

---

## Architecture

![SmartHire Architecture Diagram](docs/architecture.png)

```mermaid
flowchart TD
    UI["Streamlit Web App (app.py)"] --> Agent["MockInterviewAgent (interview_agent.py)"]
    CLI["CLI Runner (main.py)"] --> Agent
    Q["Question Engine (questions.py)"] --> UI
    Q --> CLI
    Agent <-->|"JSON Prompts & Evaluations"| LLM["Ollama Client (llm_engine.py)"]
    Q <-->|"Dynamic Question Generation"| LLM
    LLM <-->|"HTTP /api/generate"| Ollama["Local Ollama (Llama 3)"]
    Agent -->|"Final Score & Summary Data"| Rep["Report Generator (report_generator.py)"]
    Rep --> PDF["Downloadable PDF Scorecard"]
    Rep --> TXT["Timestamped TXT Report"]
```

---

## Screenshots

| Setup & Overview | Active Interview Question |
| :---: | :---: |
| ![Setup Screen](docs/screenshot_setup.png) | ![Interview Screen](docs/screenshot_interview.png) |

| Adaptive Follow-Up & Feedback | Final Report & PDF Download |
| :---: | :---: |
| ![Follow-up Screen](docs/screenshot_followup.png) | ![Final Report Screen](docs/screenshot_report.png) |

---

## Project Structure

```text
SmartHire-AI-Agent/
├── app.py                  # Streamlit web front end with PDF/TXT download
├── main.py                 # Interactive CLI entry point
├── interview_agent.py      # MockInterviewAgent (JSON scoring, adaptive follow-ups, summaries)
├── llm_engine.py           # Ollama REST client (JSON mode, timeout, health check)
├── questions.py            # Seed question bank & unlimited AI question_stream()
├── report_generator.py     # Collision-safe TXT archival & styled ReportLab PDF export
├── test_smart_hire.py      # Unit & Streamlit AppTest suite
├── requirements.txt        # Python dependencies
├── LICENSE                 # MIT License
├── docs/                   # Architecture diagram, screenshots, and demo GIF
└── reports/                # Saved CLI TXT/PDF interview reports
```

---

## Quick Start

### 1. Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com/download) installed and running locally with the `llama3` model:

```bash
ollama pull llama3
ollama serve
```

### 2. Clone & Install Dependencies

```bash
git clone https://github.com/atharvamapari13-pixel/SmartHire-AI-Agent.git
cd SmartHire-AI-Agent
pip install -r requirements.txt
```

### 3. Run the Streamlit Web App (Recommended)

```bash
streamlit run app.py
```

### 4. Run the CLI Version

```bash
python main.py
```

### 5. Optional Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `OLLAMA_URL` | `http://localhost:11434/api/generate` | Ollama generate API endpoint |
| `OLLAMA_MODEL` | `llama3` | Local Ollama model tag |

---

## Running Tests

```bash
python -m unittest -v test_smart_hire.py
```

The test suite verifies question streaming, Ollama JSON parsing & error handling, `0–10` scoring, adaptive follow-up triggers, PDF/TXT report generation, CLI navigation, and end-to-end Streamlit `AppTest` flows.

---

## License

This project is licensed under the [MIT License](LICENSE).

## Author

**Atharva Mapari**  
MCA Student · Applied ML & Software Projects  
GitHub: [@atharvamapari13-pixel](https://github.com/atharvamapari13-pixel)
