# Task 5: AI Response Evaluation and Hallucination Check

This project tests how good an AI's answers are. The AI answers questions about a document, then each answer is checked to see whether it is correct or made up.

## What is a "hallucination"?

A hallucination is when an AI states something that is not supported by the information it was given.

## Features

- Ask your own questions about your own PDF or TXT files
- Try your own prompt
- Run 6 fixed benchmark questions to compare prompt versions
- Download benchmark results as a CSV file

## How it works

1. The document is cut into small overlapping pieces (chunks).
2. The pieces are stored in a searchable index (ChromaDB).
3. For each question, the closest pieces are given to Gemini, which writes an answer.
4. Gemini then acts as a judge and scores the answer from 1 to 5 for correctness, relevance and completeness, and flags hallucinations.
5. In the benchmark, a simple Python rule also checks for required words.

A benchmark question passes only if the Python check is OK and the judge finds no hallucination. If the judge is unavailable, only the Python check is used.

## Prompt versions

| Version | Instruction style |
|---|---|
| `A_strict` | Use only the context, otherwise say "I don't know" |
| `B_task1_style` | Simple English, direct answer then bullet points, no inventing |
| `C_loose` | "Answer the question. Be helpful." |

## Results

| Version | Passed | Hallucinations | Average correctness |
|---|---|---|---|
| `A_strict` | 6 / 6 | 0 | 5.0 |
| `B_task1_style` | 6 / 6 | 0 | 5.0 |
| `C_loose` | 4 / 6 | 0 | 5.0 |

`C_loose` did not make anything up. It failed two questions because it did not use the words "I don't know", which the Python check looks for.

## Project files

| File | Purpose |
|---|---|
| `app.py` | The web page (Streamlit) |
| `rag_core.py` | Reads documents, searches them and answers |
| `evaluator.py` | Python check and Gemini judge |
| `prompt_tester.py` | Compares prompt versions |
| `test_set.py` | The 6 questions and correct answers |
| `sample_docs/sample.txt` | Sample internship offer letter |
| `requirements.txt` | Python packages needed |

## Setup (Windows)

You need Python 3.10 or newer and a Gemini API key.

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Create a file named `.env`:

```
GEMINI_API_KEY=your_api_key_here
```

You can also set `CHAT_MODEL` and `EMBED_MODEL` in this file.

## Run

```bash
streamlit run app.py
```

## Limitations

- The benchmark has only 6 questions on one short document, so high scores do not prove the AI is always right.
- Gemini judges answers from the same model, so it may miss its own mistakes.
- Scanned (image-only) PDFs are not supported.
- Document text is sent to Google, so do not upload private files.