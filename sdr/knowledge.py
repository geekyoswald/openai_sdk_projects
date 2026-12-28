"""Company knowledge base: find the facts in knowledge/ that are relevant to a piece of text.

How it works (RAG = retrieval-augmented generation):
  1. Each document is split into chunks (one per "## heading" section; long ones are split further).
  2. Each chunk is turned into an embedding: a list of numbers that captures its meaning.
  3. To search, the question is embedded the same way, and the chunks whose embeddings
     are closest to it (highest cosine similarity) are returned.
The chunks and their embeddings are saved in knowledge/.index.json. When a document is added,
changed or removed, only the new chunks are embedded, and the change is recorded so the bot can tell you.
"""

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path

from openai import AsyncOpenAI
from pypdf import PdfReader

from sdr.config import KNOWLEDGE_FOLDER, require_env

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / KNOWLEDGE_FOLDER
INDEX_FILE = KNOWLEDGE_DIR / ".index.json"
EMBEDDING_MODEL = "text-embedding-3-small"
GUIDELINES_FILE = "approved_claims.md"  # always given to the agents in full, not searched
SUPPORTED = {".md", ".txt", ".pdf"}
MAX_CHUNK_WORDS = 180  # longer sections are split, so a chunk stays about one idea
MIN_SCORE = 0.25  # ignore chunks that are barely related to the question

_index: list[dict] | None = None  # the index, kept in memory after the first load
_changes: list[str] = []  # what changed since the bot last told you
_lock = asyncio.Lock()
_file_cache: dict[Path, tuple[int, list[dict]]] = {}  # file -> (modified time, its chunks)


def drive_configured() -> bool:
    key_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
    return bool(os.getenv("GOOGLE_DRIVE_FOLDER_ID", "").strip() and key_file and Path(key_file).exists())


def _find_documents(folder: Path) -> list[Path]:
    skip = {"README.md", GUIDELINES_FILE}
    return sorted(
        p for p in folder.rglob("*")
        if p.suffix.lower() in SUPPORTED and p.name not in skip and not p.name.startswith(".")
    )


def _document_files() -> list[Path]:
    """Google Drive is the single source of truth when it is set up, even while it is empty.
    The files in the repo folder are only a starter set, used when Drive isn't connected."""
    if drive_configured():
        return _find_documents(KNOWLEDGE_DIR / "drive")
    return _find_documents(KNOWLEDGE_DIR)


def _read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    return path.read_text(errors="ignore")


def _split_long(text: str) -> list[str]:
    """Pack paragraphs into pieces of at most MAX_CHUNK_WORDS words."""
    pieces, current = [], []
    for paragraph in re.split(r"\n\s*\n", text):
        words = paragraph.split()
        while len(words) > MAX_CHUNK_WORDS:  # one huge paragraph: cut it by words
            if current:
                pieces.append(" ".join(current)); current = []
            pieces.append(" ".join(words[:MAX_CHUNK_WORDS])); words = words[MAX_CHUNK_WORDS:]
        if len(current) + len(words) > MAX_CHUNK_WORDS and current:
            pieces.append(" ".join(current)); current = []
        current += words
    if current:
        pieces.append(" ".join(current))
    return pieces


def _chunks_of(path: Path) -> list[dict]:
    source = path.relative_to(KNOWLEDGE_DIR).as_posix()
    updated = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    text = _read_text(path).strip()
    if not text:
        return []
    first = text.splitlines()[0]
    title = first.lstrip("# ").strip() if first.startswith("#") else path.stem.replace("_", " ")
    chunks = []
    for section in re.split(r"\n(?=## )", text):
        lines = section.strip().splitlines()
        heading = lines[0].lstrip("# ").strip()
        has_heading = lines[0].startswith("#")
        body = "\n".join(lines[1:] if has_heading else lines).strip()
        if not body:
            continue
        label = title if (heading == title or not has_heading) else f"{title}: {heading}"
        pieces = _split_long(body)
        for number, piece in enumerate(pieces, 1):
            part = f" (part {number})" if len(pieces) > 1 else ""
            chunks.append({"source": source, "updated": updated, "label": label + part, "text": f"{label}{part}\n{piece}"})
    return chunks


def split_into_chunks() -> list[dict]:
    """All chunks of all documents. A file is only re-read when it has changed."""
    chunks, seen = [], set()
    for path in _document_files():
        seen.add(path)
        modified = path.stat().st_mtime_ns
        if path not in _file_cache or _file_cache[path][0] != modified:
            _file_cache[path] = (modified, _chunks_of(path))
        chunks += _file_cache[path][1]
    for gone in set(_file_cache) - seen:
        del _file_cache[gone]
    return chunks


async def _embed(texts: list[str]) -> list[list[float]]:
    client = AsyncOpenAI(api_key=require_env("OPENAI_API_KEY"))
    embeddings = []
    for start in range(0, len(texts), 100):
        response = await client.embeddings.create(model=EMBEDDING_MODEL, input=texts[start:start + 100])
        embeddings += [item.embedding for item in response.data]
    return embeddings


def _describe_changes(old: list[dict], new: list[dict]) -> list[str]:
    """Compare two versions of the index, file by file."""
    def by_file(chunks):
        files: dict[str, set[str]] = {}
        for c in chunks:
            files.setdefault(c["source"], set()).add(c["text"])
        return files
    before, after = by_file(old), by_file(new)
    lines = []
    for source in sorted(after):
        if source not in before:
            lines.append(f"📄 New: {source} ({len(after[source])} passages)")
        elif after[source] != before[source]:
            lines.append(f"📝 Updated: {source}")
    lines += [f"🗑️ Removed: {source}" for source in sorted(set(before) - set(after))]
    return lines


async def get_index() -> list[dict]:
    """The index of all chunks. Rebuilds the parts that changed, embedding only new chunks."""
    global _index
    async with _lock:
        chunks = split_into_chunks()
        if _index is None and INDEX_FILE.exists():
            saved = json.loads(INDEX_FILE.read_text())
            if saved.get("model") == EMBEDDING_MODEL:
                _index = saved["chunks"]

        old = _index or []
        key = lambda c: (c["text"], c.get("updated"))
        if _index is not None and [key(c) for c in old] == [key(c) for c in chunks]:
            return _index

        known = {c["text"]: c["embedding"] for c in old}
        missing = [c["text"] for c in chunks if c["text"] not in known]
        if missing:
            known.update(zip(missing, await _embed(missing)))
        _index = [{**c, "embedding": known[c["text"]]} for c in chunks]
        INDEX_FILE.write_text(json.dumps({"model": EMBEDDING_MODEL, "chunks": _index}))
        _changes.extend(_describe_changes(old, _index))
        return _index


def take_changes() -> list[str]:
    """What changed since you last asked (and forget it, so you're only told once)."""
    changes = list(_changes)
    _changes.clear()
    return changes


def _rank(index: list[dict], query_embedding: list[float]) -> list[dict]:
    # OpenAI embeddings have length 1, so the dot product is the cosine similarity.
    scored = [{**c, "score": sum(a * b for a, b in zip(query_embedding, c["embedding"]))} for c in index]
    scored.sort(key=lambda c: c["score"], reverse=True)
    return scored


SAME_TOPIC = 0.8  # two passages this similar are treated as two versions of the same fact


def _prefer_newer(results: list[dict], index: list[dict]) -> list[dict]:
    """If a newer document holds a near-duplicate of a passage, use the newer one instead."""
    final: dict[tuple, dict] = {}
    for r in results:
        best = r
        for c in index:
            same_fact = sum(a * b for a, b in zip(r["embedding"], c["embedding"])) >= SAME_TOPIC
            if c["source"] != r["source"] and same_fact and c["updated"] > best["updated"]:
                best = {**c, "score": r["score"]}
        final.setdefault((best["source"], best["label"]), best)
    return list(final.values())


async def search(query: str, k: int = 3) -> list[dict]:
    """Return the k chunks closest in meaning to the query, best first."""
    index = await get_index()
    query_embedding = (await _embed([query[:3000]]))[0]
    found = [c for c in _rank(index, query_embedding)[:k] if c["score"] >= MIN_SCORE]
    return _prefer_newer(found, index)


async def search_many(queries: list[str], k: int = 3, limit: int = 6) -> list[dict]:
    """Search with several queries at once and merge the results (best score per passage)."""
    index = await get_index()
    embeddings = await _embed([q[:3000] for q in queries])
    best: dict[tuple, dict] = {}
    for embedding in embeddings:
        for c in _rank(index, embedding)[:k]:
            key = (c["source"], c["label"])
            if c["score"] >= MIN_SCORE and (key not in best or c["score"] > best[key]["score"]):
                best[key] = c
    merged = sorted(best.values(), key=lambda c: c["score"], reverse=True)[:limit]
    return _prefer_newer(merged, index)


def facts_text(chunks: list[dict]) -> str:
    """The retrieved chunks, formatted to paste into a prompt."""
    return "\n\n".join(
        f"[{c['source']} · last updated {c.get('updated', 'unknown')}]\n{c['text']}" for c in chunks
    ) or "(no relevant facts found)"


def guidelines_text() -> str:
    """The sales messaging rules: always included, because they must apply to every email."""
    drive_copy = KNOWLEDGE_DIR / "drive" / GUIDELINES_FILE  # the Drive version wins, so you can edit rules there
    if drive_configured() and drive_copy.exists():
        return drive_copy.read_text()
    return (KNOWLEDGE_DIR / GUIDELINES_FILE).read_text()


def source_names(chunks: list[dict]) -> str:
    return ", ".join(sorted({c["source"] for c in chunks})) or "none"


def summary() -> str:
    """One line per document, for the /docs command."""
    counts: dict[str, int] = {}
    for c in _index or []:
        counts[c["source"]] = counts.get(c["source"], 0) + 1
    lines = [f"• {name} ({n} passages)" for name, n in sorted(counts.items())]
    return f"📚 {len(counts)} documents, {sum(counts.values())} passages:\n" + "\n".join(lines)
