"""Cloud generation providers (docs/adr/0006-offline-retrieval-cloud-generation.md).

Retrieval never calls this module. Generation — chat answers and file
summaries — requires a user-supplied API key; without one the callers
degrade to retrieval-only responses with needsApiKey=True. No local
generative model exists by decision.
"""

import httpx

from .settings_store import PROVIDERS, get_api_key


class LLMError(Exception):
    """A provider call failed. The message is safe to show the user."""


def _safe_detail(resp: httpx.Response) -> str:
    try:
        return resp.json().get("error", {}).get("message", resp.text[:200])
    except Exception:
        return resp.text[:200]


def _generate(provider: str, key: str, system: str, prompt: str, max_tokens: int) -> str:
    if provider != "anthropic":
        raise LLMError(f"provider '{provider}' is not supported yet — start with Claude")
    cfg = PROVIDERS["anthropic"]
    try:
        resp = httpx.post(
            f"{cfg['base_url']}/v1/messages",
            headers={
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": cfg["model"],
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise LLMError(f"could not reach {cfg['label']}: {exc}") from exc
    if resp.status_code != 200:
        raise LLMError(f"{cfg['label']} API error {resp.status_code}: {_safe_detail(resp)}")
    text = "".join(block.get("text", "") for block in resp.json().get("content", []))
    if not text.strip():
        raise LLMError(f"{cfg['label']} returned an empty response")
    return text.strip()


def generation_ready() -> bool:
    return get_api_key() is not None


def generate_answer(query: str, citations: list[dict]) -> str | None:
    """Grounded answer from retrieved citations, or None when no key is set."""
    creds = get_api_key()
    if creds is None:
        return None
    provider, key = creds
    context = "\n\n".join(
        f"[{i}] {c['file']} ({c['location']}):\n{c['excerpt']}"
        for i, c in enumerate(citations, 1)
    )
    system = (
        "You answer questions about the user's personal files using ONLY the "
        "provided vault excerpts. Cite sources inline as [1], [2] matching the "
        "excerpt numbers. If the excerpts do not contain the answer, say so "
        "plainly instead of guessing."
    )
    prompt = f"Vault excerpts:\n\n{context}\n\nQuestion: {query}"
    return _generate(provider, key, system, prompt, max_tokens=1024)


def summarize_file(filename: str, chunks: list[str]) -> str | None:
    """Summary of one file's chunks, or None when no key is set."""
    creds = get_api_key()
    if creds is None:
        return None
    provider, key = creds
    context = "\n\n".join(f"[{i}] {chunk}" for i, chunk in enumerate(chunks, 1))
    system = (
        "You summarize documents concisely in 3-5 bullet points, using only "
        "the provided content. Do not invent facts."
    )
    prompt = f"Document: {filename}\n\nContent:\n{context}"
    return _generate(provider, key, system, prompt, max_tokens=1024)