from dataclasses import dataclass


@dataclass
class Section:
    page: int | None = None
    heading: str | None = None
    text: str = ""


@dataclass
class Chunk:
    text: str
    page: int | None = None
    section: str | None = None


def _tokens(text: str) -> int:
    return len(text.split())


def chunk_sections(
    sections: list[Section],
    target_tokens: int = 350,
    overlap_tokens: int = 40,
) -> list[Chunk]:
    segments: list[Section] = []
    for section in sections:
        if _tokens(section.text) <= target_tokens:
            segments.append(section)
        else:
            words = section.text.split()
            start = 0
            while start < len(words):
                window = " ".join(words[start : start + target_tokens])
                segments.append(Section(page=section.page, heading=section.heading, text=window))
                start += max(target_tokens - overlap_tokens, 1)

    chunks: list[Chunk] = []
    i = 0
    while i < len(segments):
        first_heading = None
        chunk: list[Section] = []
        tokens = 0
        while i < len(segments):
            seg = segments[i]
            size = _tokens(seg.text)
            if tokens + size > target_tokens and chunk:
                break
            if first_heading is None and seg.heading:
                first_heading = seg.heading
            chunk.append(seg)
            tokens += size
            i += 1
        chunks.append(_build(chunk, first_heading))

        if len(chunk) >= 2:
            carry = 0
            rewind = 0
            for seg in reversed(chunk):
                size = _tokens(seg.text)
                if carry + size > overlap_tokens:
                    break
                carry += size
                rewind += 1
            rewind = min(rewind, len(chunk) - 1)
            i -= rewind

    return chunks


def _build(segs: list[Section], heading: str | None) -> Chunk:
    text = "\n\n".join(s.text for s in segs if s.text)
    page = next((s.page for s in segs if s.page is not None), None)
    if heading:
        text = f"{heading}\n\n{text}"
    return Chunk(text=text, page=page, section=heading)