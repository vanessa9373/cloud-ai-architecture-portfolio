"""LLM backends behind one interface: `LLMClient.generate(system, user) -> str`.

- `StubLLMClient`: zero-dependency, offline. Builds an extractive answer
  directly from the cited context sentences so `scripts/run_demo.py` works
  with nothing installed and demonstrates citation behavior deterministically.
- `AnthropicLLMClient`: real generation via the `anthropic` SDK, used when
  RAG_LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY is set.
"""
from __future__ import annotations

import os
import re
from abc import ABC, abstractmethod


class LLMClient(ABC):
    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 500) -> str:
        ...


class StubLLMClient(LLMClient):
    """Deterministic offline 'generation' used for local demos and tests.

    It does not call any network service. It extracts the sentences from
    the context sources most lexically relevant to the question and stitches
    them into an answer, preserving the [S#] citation tags — enough to
    exercise the full pipeline (retrieval -> prompt -> attributed answer)
    without an API key.
    """

    _SOURCE_BLOCK_RE = re.compile(r"\[(S\d+)\][^\n]*\n(.+?)(?=\n\n\[S\d+\]|\Z)", re.DOTALL)
    _SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 500) -> str:
        context_section = user_prompt.split("QUESTION:")[0]
        question = user_prompt.split("QUESTION:", 1)[-1].split("ANSWER")[0].strip()

        if "(no relevant sources retrieved)" in context_section:
            return (
                "I don't have enough approved context to answer this confidently. "
                "No sources were retrieved that are relevant to this question."
            )

        q_tokens = set(re.findall(r"[a-z0-9]+", question.lower()))
        candidates: list[tuple[float, str, str]] = []  # (score, sentence, tag)
        for tag, body in self._SOURCE_BLOCK_RE.findall(context_section):
            for sentence in self._SENTENCE_RE.split(body.strip()):
                sentence = sentence.strip()
                if not sentence:
                    continue
                s_tokens = set(re.findall(r"[a-z0-9]+", sentence.lower()))
                overlap = len(q_tokens & s_tokens)
                if overlap:
                    candidates.append((overlap, sentence, tag))

        if not candidates:
            first_tag_match = re.search(r"\[(S\d+)\]", context_section)
            first_tag = first_tag_match.group(1) if first_tag_match else "S1"
            return (
                "The retrieved sources do not directly address this question in enough "
                f"detail to answer confidently [{first_tag}]."
            )

        candidates.sort(key=lambda c: c[0], reverse=True)
        top = candidates[:3]
        top.sort(key=lambda c: c[2])  # stable citation order
        answer_sentences = [f"{sentence} [{tag}]" for _score, sentence, tag in top]
        return " ".join(answer_sentences)


class AnthropicLLMClient(LLMClient):
    def __init__(self, model: str = "claude-sonnet-5"):
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - exercised only with real deployment
            raise RuntimeError(
                "The 'anthropic' package is required for RAG_LLM_PROVIDER=anthropic. "
                "Install it with `pip install anthropic`."
            ) from exc
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 500) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(block.text for block in response.content if getattr(block, "type", None) == "text")


def get_llm_client(provider: str = "stub", model: str = "claude-sonnet-5") -> LLMClient:
    if provider == "stub":
        return StubLLMClient()
    if provider == "anthropic":
        return AnthropicLLMClient(model=model)
    raise ValueError(f"Unknown LLM provider: {provider}")
