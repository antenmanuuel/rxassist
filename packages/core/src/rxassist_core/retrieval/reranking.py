"""Score passages by reading each one together with the question."""

from typing import TYPE_CHECKING, Any, Protocol

from rxassist_core.config import Settings
from rxassist_core.retrieval.local_model import LocalModel

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder


class Reranker(Protocol):
    def score(self, question: str, passages: list[str]) -> list[float]: ...


class CrossEncoderReranker(LocalModel["CrossEncoder"]):
    def __init__(self, settings: Settings, *, allow_download: bool = False) -> None:
        super().__init__(
            settings.reranker_model, settings.reranker_revision, allow_download=allow_download
        )

    def _create(self, name: str, options: dict[str, Any]) -> "CrossEncoder":
        from sentence_transformers import CrossEncoder

        model: CrossEncoder = CrossEncoder(name, max_length=512, **options)
        return model

    def score(self, question: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        pairs = [(question, passage) for passage in passages]
        return [float(value) for value in self.load().predict(pairs, show_progress_bar=False)]
