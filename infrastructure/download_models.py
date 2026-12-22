"""Download the two search models while the image is built."""

import os

from rxassist_core.config import Settings
from rxassist_core.retrieval.embedding import BgeEmbedder
from rxassist_core.retrieval.reranking import CrossEncoderReranker

# Settings need an address, but nothing connects to it.
os.environ["RXASSIST_DATABASE_URL"] = "postgresql+asyncpg://unused"
settings = Settings()
BgeEmbedder(settings, allow_download=True).load()
CrossEncoderReranker(settings, allow_download=True).load()
