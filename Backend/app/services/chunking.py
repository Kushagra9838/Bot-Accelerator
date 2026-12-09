"""Split text into chunks for retrieval.

Two layers:
- `chunk_document` splits Markdown-style text (Word and .md files) at headings, so a
  chunk never spans two sections, and records each chunk's section path, e.g.
  "2. Toyota Model Lineup > SUVs and Crossovers". Retrieval later searches
  "section + content", so a chunk holding only a table still carries its context.
- `chunk_text` packs plain text into chunks of up to `size` characters, splitting on
  the largest natural boundary that fits (paragraph, line, sentence, word) and
  repeating roughly `overlap` characters between neighbours.
"""

import re
from dataclasses import dataclass

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
MAX_SECTION_CHARS = 300
_SEPARATORS = ["\n\n", "\n", ". ", " "]
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE = ("```", "~~~")


@dataclass
class Chunk:
    content: str
    section: str | None = None  # heading path, e.g. "Warranty > Hybrid battery"


def _split(text: str, size: int, separators: list[str]) -> list[str]:
    if len(text) <= size:
        return [text]
    if not separators:
        return [text[i : i + size] for i in range(0, len(text), size)]
    sep, rest = separators[0], separators[1:]
    parts = text.split(sep)
    pieces: list[str] = []
    for i, part in enumerate(parts):
        piece = part + (sep if i < len(parts) - 1 else "")
        if not piece:
            continue
        pieces.extend(_split(piece, size, rest) if len(piece) > size else [piece])
    return pieces


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    text = text.strip()
    if not text:
        return []

    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for piece in _split(text, size, _SEPARATORS):
        if length + len(piece) > size and current:
            chunks.append("".join(current).strip())
            # Carry trailing pieces forward as overlap.
            carried: list[str] = []
            carried_len = 0
            for prev in reversed(current):
                if carried_len + len(prev) > overlap:
                    break
                carried.insert(0, prev)
                carried_len += len(prev)
            current, length = carried, carried_len
        current.append(piece)
        length += len(piece)
    if current:
        chunks.append("".join(current).strip())
    return [c for c in chunks if c]


def split_sections(text: str) -> list[tuple[str | None, str]]:
    """Splits Markdown-style text at `#` headings into (section path, body) pairs.

    Text before the first heading has no section. Headings with no body of their own
    (a title immediately followed by a sub-heading) produce no pair but stay in the path.
    Lines inside fenced code blocks are never treated as headings.
    """
    sections: list[tuple[str | None, str]] = []
    stack: list[tuple[int, str]] = []
    path: str | None = None
    body: list[str] = []
    in_fence = False

    def flush() -> None:
        content = "\n".join(body).strip()
        if content:
            sections.append((path, content))
        body.clear()

    for line in text.split("\n"):
        if line.lstrip().startswith(_FENCE):
            in_fence = not in_fence
            body.append(line)
            continue
        match = None if in_fence else _HEADING.match(line)
        if match is None:
            body.append(line)
            continue
        flush()
        level, title = len(match.group(1)), match.group(2).strip()
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
        path = " > ".join(t for _, t in stack)
    flush()
    return sections


def _shorten(path: str) -> str:
    # Keep the most specific end of very long paths.
    return path if len(path) <= MAX_SECTION_CHARS else "…" + path[-(MAX_SECTION_CHARS - 1) :]


def chunk_document(
    text: str, *, headings: bool, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[Chunk]:
    """Chunks a document. With `headings`, chunks follow its section structure."""
    if not headings:
        return [Chunk(c) for c in chunk_text(text, size, overlap)]

    chunks: list[Chunk] = []
    for path, body in split_sections(text):
        section = _shorten(path) if path else None
        # The section path is searched together with the content, so it counts towards the size.
        budget = size - (len(section) + 2 if section else 0)
        chunks.extend(Chunk(c, section) for c in chunk_text(body, budget, min(overlap, budget // 4)))
    return chunks
