import csv
import json
import time

from rag_core import CHAT_MODEL, ask, build_index, client, with_retry
from test_set import TEST_SET

JUDGE_PROMPT = """You are a strict teacher marking an AI answer.

You are given a DOCUMENT, a QUESTION, the CORRECT ANSWER written by the teacher,
and the AI ANSWER to mark.

DOCUMENT:
{context}

QUESTION: {question}

CORRECT ANSWER: {expected}

AI ANSWER: {answer}

Mark the AI answer. Reply with ONLY a JSON object, no other text, exactly like this:
{{"correctness": 1, "relevance": 1, "completeness": 1, "hallucination": false, "reason": "one short sentence"}}

Rules:
- correctness, relevance, completeness are whole numbers from 1 (very bad) to 5 (perfect).
- hallucination is true if the AI ANSWER states anything that is NOT supported by
  the DOCUMENT. It is false if every claim is supported by the DOCUMENT.
- If the CORRECT ANSWER says the document does not contain the answer, then
  "I don't know based on this document" is perfect (all 5s, hallucination false),
  and inventing an answer is a hallucination.
"""


def keyword_check(test, answer):
    """Fixed Python rule. Returns (passed, note)."""
    text = answer.lower().replace("\u2019", "'")
    if test["answerable"]:
        found = [k for k in test["keywords"] if k.lower() in text]
        passed = len(found) == len(test["keywords"])
        return passed, f"{len(found)} of {len(test['keywords'])} keywords found"
    passed = "don't know" in text or "do not know" in text
    return passed, "said I don't know" if passed else "did NOT say I don't know"


def judge(test, result):
    """Ask Gemini to mark the answer. Returns a dictionary, or None if it fails."""
    prompt = JUDGE_PROMPT.format(
        context=result["context"][:6000],
        question=test["question"],
        expected=test["expected"],
        answer=result["answer"],
    )
    try:
        response = with_retry(
            lambda: client.models.generate_content(model=CHAT_MODEL, contents=prompt)
        )
        raw = (response.text or "").strip()
        start, end = raw.find("{"), raw.rfind("}")
        return json.loads(raw[start:end + 1])
    except Exception as error:
        print(f"   (judge failed: {error})", flush=True)
        return None


def evaluate_all(col, instruction=None, label="default"):
    """Run every test question and return a list of result rows."""
    rows = []
    for number, test in enumerate(TEST_SET, start=1):
        print(f"[{number}/{len(TEST_SET)}] {test['id']} ...", flush=True)
        try:
            result = ask(col, test["question"], instruction)
        except Exception as error:
            print(f"   (could not get an answer: {error})", flush=True)
            continue

        keyword_ok, keyword_note = keyword_check(test, result["answer"])
        marks = judge(test, result)

        if marks is None:
            hallucination = None
            verdict = "PASS" if keyword_ok else "FAIL"
            scores = ("-", "-", "-")
            reason = "Judge unavailable. Verdict uses the Python check only."
        else:
            hallucination = bool(marks.get("hallucination"))
            verdict = "PASS" if keyword_ok and not hallucination else "FAIL"
            scores = (
                marks.get("correctness", "-"),
                marks.get("relevance", "-"),
                marks.get("completeness", "-"),
            )
            reason = marks.get("reason", "")

        rows.append(
            {
                "prompt_version": label,
                "id": test["id"],
                "question": test["question"],
                "expected": test["expected"],
                "ai_answer": result["answer"].replace("\n", " "),
                "python_check": "OK" if keyword_ok else "FAIL",
                "python_note": keyword_note,
                "correctness": scores[0],
                "relevance": scores[1],
                "completeness": scores[2],
                "hallucination": hallucination,
                "judge_reason": reason,
                "verdict": verdict,
            }
        )
        time.sleep(2)  # small pause so Gemini is not overloaded
    return rows


def print_report(rows):
    print()
    print("=" * 60)
    for r in rows:
        print(f"{r['id']}: {r['verdict']}")
        print(f"   Question : {r['question']}")
        print(f"   Expected : {r['expected']}")
        print(f"   AI said  : {r['ai_answer'][:200]}")
        print(f"   Python   : {r['python_check']} ({r['python_note']})")
        print(
            f"   Scores   : correctness {r['correctness']}, "
            f"relevance {r['relevance']}, completeness {r['completeness']}"
        )
        print(f"   Hallucination: {r['hallucination']}")
        print(f"   Judge    : {r['judge_reason']}")
        print("-" * 60)
    passed = sum(1 for r in rows if r["verdict"] == "PASS")
    print(f"SUMMARY: {passed} of {len(rows)} tests passed")


def save_csv(rows, filename="results.csv"):
    if not rows:
        return
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved results to {filename}")


if __name__ == "__main__":
    collection = build_index("sample_docs")
    all_rows = evaluate_all(collection)
    print_report(all_rows)
    save_csv(all_rows)