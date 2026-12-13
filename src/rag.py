"""Manual search (RAG): PDF -> page-tagged chunks -> vector index + keyword index.

Every chunk remembers which manual and which page it came from, so answers can cite pages.
Search is hybrid: meaning-based (multilingual sentence embeddings in FAISS) + exact-word
(TF-IDF), which is more reliable for technical words like "bearing" or "insulation".
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .config import EMBED_MODEL, MANUALS_DIR, PROCESSED_DIR

INDEX_DIR = PROCESSED_DIR / "rag"
CHUNK_CHARS = 900
OVERLAP = 150

MANUAL_TITLES = {
    "abb_lv_motor_manual.pdf": "ABB Low Voltage Motors Manual",
    "grundfos_cr_pump_manual.pdf": "Grundfos CR/CRI/CRN Pump Manual",
}


@dataclass
class Hit:
    text: str
    manual: str
    page: int
    score: float


def _clean(text: str) -> str:
    text = text.replace("\t", " ")
    text = re.sub(r"\.{4,}", " ", text)         # table-of-contents dot leaders
    text = re.sub(r"[  ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _one_line(s) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


_HEADER_WORDS = {"cause", "remedy", "trouble", "what to do", "fault"}


def _find_heading(text: str) -> str:
    """Pick the problem title above a table, e.g. '10.2 The motor-protective breaker trips...'."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    lines = [ln for ln in lines if ln.lower() not in _HEADER_WORDS]
    for i in range(len(lines) - 1, -1, -1):
        if re.match(r"^\d+(\.\d+)+\s", lines[i]):
            return _one_line(" ".join(lines[i:i + 2]))
    return _one_line(lines[-1]) if lines else ""


def _mostly_english(text: str) -> bool:
    return sum(c.isascii() for c in text) / max(len(text), 1) > 0.9


def _table_chunks(page, title: str, fname: str, pno: int) -> list[dict]:
    """Turn troubleshooting tables into self-contained 'Problem / Cause / Fix' chunks.

    Tables split across text lose their meaning in plain chunks; here every chunk keeps
    the problem heading together with all of its causes and remedies.
    """
    import pymupdf

    out = []
    try:
        tables = sorted(page.find_tables().tables, key=lambda t: t.bbox[1])
    except Exception:
        return out
    prev_bottom = 0
    for t in tables:
        rows = [[_one_line(c) for c in r] for r in t.extract()]
        rows = [r for r in rows if any(r)]
        if len(rows) < 2:
            continue
        header = [h.lower() for h in rows[0]]
        is_fix_table = any(k in " ".join(header) for k in ("cause", "remedy", "what to do", "trouble"))
        if not is_fix_table:
            prev_bottom = t.bbox[3]
            continue
        # The problem title sits just above the table (e.g. "1. Motor does not run when started").
        above = page.get_textbox(pymupdf.Rect(t.bbox[0], max(prev_bottom, t.bbox[1] - 60),
                                              page.rect.width, t.bbox[1]))
        heading = _find_heading(above)
        prev_bottom = t.bbox[3]
        if len(header) >= 3:  # ABB style: TROUBLE | CAUSE | WHAT TO DO (trouble carries down)
            groups: dict[str, list[str]] = {}
            current = heading or "Problem"
            for r in rows[1:]:
                if r[0]:
                    current = r[0]
                groups.setdefault(current, []).append(f"- Cause: {r[1]} -> Fix: {r[2]}")
            for problem, lines in groups.items():
                text = f"TROUBLESHOOTING. Problem: {problem}\n" + "\n".join(lines)
                out.append({"text": text, "manual": title, "file": fname, "page": pno + 1, "kind": "table"})
        else:  # Grundfos style: heading above, then Cause | Remedy
            lines = [f"- Cause: {r[0]} -> Fix: {r[-1]}" for r in rows[1:]]
            text = f"TROUBLESHOOTING. Problem: {heading}\n" + "\n".join(lines)
            out.append({"text": text, "manual": title, "file": fname, "page": pno + 1, "kind": "table"})
    return out


def extract_chunks() -> list[dict]:
    import pymupdf

    chunks = []
    for pdf in sorted(MANUALS_DIR.glob("*.pdf")):
        title = MANUAL_TITLES.get(pdf.name, pdf.stem.replace("_", " ").title())
        doc = pymupdf.open(pdf)
        for pno in range(doc.page_count):
            page = doc[pno]
            text = _clean(page.get_text())
            if len(text) < 80 or not _mostly_english(text):
                continue
            if len(re.findall(r"(?:\. ){4,}", text)) > 3:  # table-of-contents page
                continue
            chunks.extend(_table_chunks(page, title, pdf.name, pno))
            start = 0
            while start < len(text):
                piece = text[start:start + CHUNK_CHARS]
                chunks.append({"text": piece, "manual": title, "file": pdf.name,
                               "page": pno + 1, "kind": "text"})
                if start + CHUNK_CHARS >= len(text):
                    break
                start += CHUNK_CHARS - OVERLAP
    return chunks


@lru_cache(maxsize=1)
def embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBED_MODEL)


def build_index() -> None:
    import faiss

    chunks = extract_chunks()
    emb = embedder().encode(
        [f"{c['manual']} page {c['page']}: {c['text']}" for c in chunks],
        batch_size=32, normalize_embeddings=True, show_progress_bar=False,
    ).astype("float32")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    faiss.write_index(index, str(INDEX_DIR / "manuals.faiss"))
    (INDEX_DIR / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    print(f"indexed {len(chunks)} chunks from {len({c['file'] for c in chunks})} manuals")


class ManualSearch:
    def __init__(self):
        import faiss
        from sklearn.feature_extraction.text import TfidfVectorizer

        if not (INDEX_DIR / "manuals.faiss").exists():
            build_index()
        self.index = faiss.read_index(str(INDEX_DIR / "manuals.faiss"))
        self.chunks = json.loads((INDEX_DIR / "chunks.json").read_text(encoding="utf-8"))
        self.tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(4, 5), sublinear_tf=True, lowercase=True)
        self.tfidf_matrix = self.tfidf.fit_transform([c["text"] for c in self.chunks])

    def search(self, query: str, k: int = 5) -> list[Hit]:
        q = embedder().encode([query], normalize_embeddings=True).astype("float32")
        sims, ids = self.index.search(q, min(len(self.chunks), 40))
        dense = np.zeros(len(self.chunks))
        dense[ids[0]] = sims[0]
        sparse = (self.tfidf_matrix @ self.tfidf.transform([query]).T).toarray().ravel()
        if sparse.max() > 0:
            sparse = sparse / sparse.max()
        score = 0.55 * dense + 0.45 * sparse
        # Troubleshooting pages are what technicians need most often.
        for i, c in enumerate(self.chunks):
            if c.get("kind") == "table":
                score[i] += 0.05
        order = np.argsort(-score)
        hits, per_page = [], {}
        for i in order:
            c = self.chunks[i]
            key = (c["file"], c["page"])
            if per_page.get(key, 0) >= 2:  # at most 2 chunks from the same page
                continue
            per_page[key] = per_page.get(key, 0) + 1
            hits.append(Hit(c["text"], c["manual"], c["page"], float(score[i])))
            if len(hits) == k:
                break
        return hits


@lru_cache(maxsize=1)
def get_search() -> ManualSearch:
    return ManualSearch()


if __name__ == "__main__":
    build_index()
