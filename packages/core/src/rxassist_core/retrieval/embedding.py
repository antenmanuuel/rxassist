"""Turn text into vectors with a BGE model that runs on this computer."""

from typing import TYPE_CHECKING, Any, Protocol

from rxassist_core.config import Settings
from rxassist_core.retrieval.local_model import LocalModel

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

# Changing this needs a migration, because the column has a fixed size.
EMBEDDING_DIMENSIONS = 384

# The model's authors recommend this for short questions, and nothing for passages.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    def count_tokens(self, text: str) -> int: ...
    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class BgeEmbedder(LocalModel["SentenceTransformer"]):
    def __init__(self, settings: Settings, *, allow_download: bool = False) -> None:
        super().__init__(
            settings.embedding_model, settings.embedding_revision, allow_download=allow_download
        )

    def _create(self, name: str, options: dict[str, Any]) -> "SentenceTransformer":
        # Importing PyTorch is slow. Commands that do not embed never pay for it.
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(name, **options)

    def count_tokens(self, text: str) -> int:
        return len(self.load().tokenizer.tokenize(text))

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([QUERY_PREFIX + text])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.load().encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [[float(value) for value in vector] for vector in vectors]
