from pathlib import Path

import pandas as pd
import streamlit as st

from evaluator import evaluate_all, judge
from prompt_tester import PROMPTS, average
from rag_core import ask, build_index

st.set_page_config(page_title="AI Evaluation - Task 5", page_icon="🧪", layout="wide")

st.title("🧪 AI Response Evaluation and Hallucination Check")
st.write(
    "Upload your own document, type your own prompt and question, or run a fixed "
    "benchmark to compare prompt versions. Each answer is checked by Gemini acting "
    "as a judge, and the benchmark also uses fixed Python rules."
)

SAMPLE_FOLDER = "sample_docs"
UPLOAD_FOLDER = Path("uploaded_docs")


@st.cache_resource(show_spinner="Reading the documents...")
def get_index(folder, signature):
    return build_index(folder)


# ---------- Sidebar (shared by both workspaces) ----------
with st.sidebar:
    st.header("📄 Your own document")
    uploaded_files = st.file_uploader(
        "Upload PDF or TXT files (optional)",
        type=["pdf", "txt"],
        accept_multiple_files=True,
    )

    own_folder = SAMPLE_FOLDER
    own_signature = "sample"
    if uploaded_files:
        UPLOAD_FOLDER.mkdir(exist_ok=True)
        for old_file in UPLOAD_FOLDER.glob("*"):
            if old_file.is_file():
                old_file.unlink()
        for f in uploaded_files:
            (UPLOAD_FOLDER / Path(f.name).name).write_bytes(f.getvalue())
        own_folder = str(UPLOAD_FOLDER)
        own_signature = "|".join(f"{f.name}:{f.size}" for f in uploaded_files)
        st.success("Live Evaluation is using: " + ", ".join(f.name for f in uploaded_files))
    else:
        st.info("Live Evaluation is using the sample document (sample.txt).")

    st.header("✍️ Your own prompt")
    custom_prompt = st.text_area(
        "Type your own instruction for the AI (optional)",
        height=140,
        placeholder="Example: Answer in one short sentence using only the document.",
    )
    st.caption("After typing, press Ctrl + Enter. It then appears as version Custom.")

    prompts = dict(PROMPTS)
    if custom_prompt.strip():
        prompts["Custom"] = custom_prompt.strip()

    st.header("📝 Prompt texts")
    for name, text in prompts.items():
        with st.expander(name):
            st.write(text)

# ---------- Two workspaces ----------
tab_live, tab_bench = st.tabs(["🔎 Live Evaluation", "📋 Benchmark Test Suite"])

# ===== Workspace 1: Live Evaluation (the user's own question) =====
with tab_live:
    st.subheader("Live Evaluation")
    st.write(
        "Ask any question about the document shown in the sidebar. Gemini will "
        "check whether the answer is supported by the document and score it."
    )

    with st.form("live_form"):
        own_question = st.text_input("Your question:")
        own_version = st.selectbox("Prompt version to use:", list(prompts))
        own_clicked = st.form_submit_button("Ask and check", type="primary")

    if own_clicked:
        if not own_question.strip():
            st.warning("Please type a question first.")
        else:
            try:
                collection = get_index(own_folder, own_signature)
                with st.spinner("The AI is answering and being checked..."):
                    result = ask(collection, own_question.strip(), prompts[own_version])
                    expected_text = (
                        "Not given. Judge only whether every claim in the AI answer "
                        "is supported by the document."
                    )
                    marks = judge(
                        {"question": own_question.strip(), "expected": expected_text},
                        result,
                    )

                st.subheader("AI answer")
                st.write(result["answer"])

                st.subheader("Gemini judge")
                if marks is None:
                    st.warning("The judge could not mark this answer. Please try again.")
                else:
                    st.write(
                        f"**Scores:** correctness {marks.get('correctness', '-')}, "
                        f"relevance {marks.get('relevance', '-')}, "
                        f"completeness {marks.get('completeness', '-')}"
                    )
                    if marks.get("hallucination"):
                        st.error(
                            "Hallucination found: the answer has claims the "
                            "document does not support."
                        )
                    else:
                        st.success("No hallucination found.")
                    st.write(f"**Reason:** {marks.get('reason', '')}")

                with st.expander("Sources used"):
                    st.write(", ".join(result["sources"]))
            except Exception as error:
                st.error(f"Something went wrong: {error}")

# ===== Workspace 2: Benchmark Test Suite (fixed questions) =====
with tab_bench:
    st.subheader("Benchmark Test Suite")
    st.caption(
        "The 6 benchmark questions and their correct answers are written for the "
        "sample document (sample.txt), so this workspace always uses that document."
    )
    chosen = st.multiselect(
        "Prompt versions to test",
        list(prompts),
        default=["A_strict"],
    )
    st.caption("Each version asks 6 questions. Testing more versions takes longer.")
    run_clicked = st.button("▶️ Run evaluation", type="primary")

    if run_clicked:
        if not chosen:
            st.warning("Please choose at least one prompt version.")
        else:
            try:
                collection = get_index(SAMPLE_FOLDER, "sample")
                all_rows = []
                for name in chosen:
                    with st.spinner(f"Testing {name} (this can take a few minutes)..."):
                        all_rows.extend(
                            evaluate_all(collection, prompts[name], label=name)
                        )
                st.session_state["rows"] = all_rows
            except Exception as error:
                st.error(f"Something went wrong: {error}")

    rows = st.session_state.get("rows")

    if rows:
        df = pd.DataFrame(rows)

        st.subheader("📊 Prompt comparison")
        summary = []
        for name in df["prompt_version"].unique():
            part = [r for r in rows if r["prompt_version"] == name]
            passed = sum(1 for r in part if r["verdict"] == "PASS")
            halluc = sum(1 for r in part if r["hallucination"] is True)
            summary.append(
                {
                    "Prompt version": name,
                    "Passed": f"{passed} / {len(part)}",
                    "Hallucinations found": halluc,
                    "Average correctness": average(part, "correctness"),
                    "Average relevance": average(part, "relevance"),
                    "Average completeness": average(part, "completeness"),
                }
            )
        st.table(pd.DataFrame(summary))

        st.subheader("🔍 Every question")
        for r in rows:
            icon = "✅" if r["verdict"] == "PASS" else "❌"
            with st.expander(
                f"{icon} {r['prompt_version']} | {r['id']} | {r['verdict']}"
            ):
                st.write(f"**Question:** {r['question']}")
                st.write(f"**Correct answer:** {r['expected']}")
                st.write(f"**AI answer:** {r['ai_answer']}")
                st.write(f"**Python check:** {r['python_check']} ({r['python_note']})")
                st.write(
                    f"**Scores:** correctness {r['correctness']}, "
                    f"relevance {r['relevance']}, completeness {r['completeness']}"
                )
                st.write(f"**Hallucination:** {r['hallucination']}")
                st.write(f"**Judge reason:** {r['judge_reason']}")

        st.download_button(
            "⬇️ Download results as CSV",
            df.to_csv(index=False).encode("utf-8"),
            file_name="task5_results.csv",
            mime="text/csv",
        )
    else:
        st.info("Choose prompt versions above, then click Run evaluation.")