import hashlib
import os
import time
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-2")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.8-flash")

if not API_KEY:
    raise RuntimeError("API key not found. Add GEMINI_API_KEY to the .env file.")

client = genai.Client(api_key=API_KEY)


def with_retry(fn, tries=6):
    """Run fn. If Gemini is busy (503 or 429), wait and try again."""
    for attempt in range(tries):
        try:
            return fn()
        except Exception as e:
            busy = any(code in str(e) for code in ("503", "429", "UNAVAILABLE"))
            if attempt == tries - 1 or not busy:
                raise
            time.sleep(2 ** attempt * 2)


def embed_many(texts):
    """Turn a list of texts into number lists (vectors) that can be searched."""
    vectors = []
    for i in range(0, len(texts), 50):
        batch = texts[i:i + 50]
        result = with_retry(
            lambda: client.models.embed_content(model=EMBED_MODEL, contents=batch)
        )
        got = [e.values for e in result.embeddings]
        if len(got) != len(batch):
            got = []
            for text in batch:
                single = with_retry(
                    lambda: client.models.embed_content(
                        model=EMBED_MODEL, contents=text
                    )
                )
                got.append(single.embeddings[0].values)
        vectors.extend(got)
    return vectors


def read_pages(path):
    """Read one PDF or TXT file and return a list of (page_number, text)."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        return [(n + 1, p.extract_text() or "") for n, p in enumerate(reader.pages)]
    return [(1, path.read_text(encoding="utf-8", errors="ignore"))]


def build_index(folder):
    """Read every PDF/TXT file in a folder and store the chunks in a search index."""
    folder = Path(folder)
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in (".pdf", ".txt"))
    if not files:
        raise ValueError(f"No PDF or TXT files found in {folder}")

    ids, docs, metas = [], [], []
    for file in files:
        for page, text in read_pages(file):
            for start in range(0, len(text), 800):
                chunk = text[start:start + 1000]
                if chunk.strip():
                    ids.append(str(len(ids)))
                    docs.append(chunk)
                    metas.append({"source": file.name, "page": page})
    if not docs:
        raise ValueError("No readable text found in the documents.")

    digest = hashlib.md5("".join(docs).encode("utf-8")).hexdigest()
    col = chromadb.EphemeralClient().get_or_create_collection(f"doc-{digest}")
    if col.count() == 0:
        col.add(ids=ids, documents=docs, metadatas=metas, embeddings=embed_many(docs))
    return col


def ask(col, question, instruction=None):
    """Answer a question using only the documents. Returns a dictionary."""
    found = col.query(
        query_embeddings=embed_many([question]),
        n_results=min(8, col.count()),
        include=["documents", "metadatas"],
    )
    chunks = found["documents"][0]
    metas = found["metadatas"][0]
    context = "\n\n".join(chunks)
    instruction = instruction or (
        "Answer using only the context below. "
        'If the answer is not there, say "I don\'t know based on this document."'
    )
    prompt = f"{instruction}\n\nContext:\n{context}\n\nQuestion: {question}"
    response = with_retry(
        lambda: client.models.generate_content(model=CHAT_MODEL, contents=prompt)
    )
    return {
        "question": question,
        "answer": response.text or "",
        "context": context,
        "sources": [f"{m['source']}, page {m['page']}" for m in metas],
    }