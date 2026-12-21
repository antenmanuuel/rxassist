"""Load models from the local Hugging Face cache."""

import os
from abc import ABC, abstractmethod
from threading import Lock
from typing import Any


class ModelNotAvailableError(Exception):
    """A model has not been downloaded."""


class LocalModel[T](ABC):
    def __init__(self, name: str, revision: str, *, allow_download: bool) -> None:
        self._name = name
        self._options = {
            "revision": revision,
            "local_files_only": not allow_download,
            # Fast enough for one question, and the same on every computer.
            "device": "cpu",
        }
        self._loaded: T | None = None
        self._lock = Lock()

    @abstractmethod
    def _create(self, name: str, options: dict[str, Any]) -> T: ...

    def load(self) -> T:
        """Load the model once. It takes seconds, so callers decide when."""
        with self._lock:
            if self._loaded is None:
                os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
                try:
                    self._loaded = self._create(self._name, self._options)
                except OSError as error:
                    raise ModelNotAvailableError(
                        f"{self._name} is not available. Run rxassist-index to download it."
                    ) from error
            return self._loaded
