import sys

from evaluator import evaluate_all, save_csv
from rag_core import build_index

PROMPTS = {
    "A_strict": (
        "Answer using only the context below. "
        'If the answer is not there, say "I don\'t know based on this document."'
    ),
    "B_task1_style": (
        "You are an assistant for interns. Rules: "
        "1. Answer in simple English. "
        "2. Start with a direct answer, then give up to 5 bullet points. "
        "3. Use only the context below. If you do not know something, say "
        '"I don\'t know based on this document." Never invent dates, links or policies.'
    ),
    "C_loose": "Answer the question. Be helpful.",
}


def average(rows, key):
    values = [r[key] for r in rows if isinstance(r[key], (int, float))]
    return round(sum(values) / len(values), 2) if values else "-"


if __name__ == "__main__":
    names = sys.argv[1:] or list(PROMPTS)
    for name in names:
        if name not in PROMPTS:
            print(f"Unknown prompt version: {name}")
            print("Choose from:", ", ".join(PROMPTS))
            sys.exit(1)

    collection = build_index("sample_docs")
    all_rows = []
    summary = []

    for name in names:
        print()
        print(f"##### Testing prompt version: {name} #####", flush=True)
        rows = evaluate_all(collection, PROMPTS[name], label=name)
        all_rows.extend(rows)
        passed = sum(1 for r in rows if r["verdict"] == "PASS")
        halluc = sum(1 for r in rows if r["hallucination"] is True)
        summary.append(
            (name, f"{passed}/{len(rows)}", halluc, average(rows, "correctness"))
        )

    print()
    print("=" * 60)
    print("PROMPT COMPARISON")
    print(f"{'Version':<16}{'Passed':<10}{'Hallucinations':<16}{'Avg correctness'}")
    for name, passed, halluc, avg in summary:
        print(f"{name:<16}{passed:<10}{halluc:<16}{avg}")
    print("=" * 60)

    save_csv(all_rows, "prompt_results.csv")