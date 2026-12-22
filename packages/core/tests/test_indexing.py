from unittest.mock import AsyncMock, Mock

import pytest

from rxassist_core.retrieval import indexing
from rxassist_core.retrieval.word_index import WordSearchUnavailableError


def test_both_models_are_downloaded_without_opensearch(monkeypatch: pytest.MonkeyPatch) -> None:
    reranker = Mock()
    word_index = AsyncMock()
    word_index.rebuild.side_effect = WordSearchUnavailableError("off")
    monkeypatch.setattr(indexing, "get_settings", Mock())
    monkeypatch.setattr(indexing, "create_engine", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(indexing, "Cache", Mock(return_value=AsyncMock()))
    monkeypatch.setattr(indexing, "OpenSearchIndex", Mock(return_value=word_index))
    monkeypatch.setattr(indexing, "BgeEmbedder", Mock())
    monkeypatch.setattr(indexing, "index_labels", AsyncMock(return_value=1))
    monkeypatch.setattr(indexing, "CrossEncoderReranker", reranker)
    monkeypatch.setattr("sys.argv", ["rxassist-index"])

    with pytest.raises(SystemExit, match="Search by meaning still works"):
        indexing.main()

    reranker.return_value.load.assert_called_once()
