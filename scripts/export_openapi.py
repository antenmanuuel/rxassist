"""Write the API's OpenAPI document, which the frontend types are generated from."""

import json
import os
from pathlib import Path

from rxassist_api.main import create_app

OUTPUT = Path(__file__).parents[1] / "frontend" / "openapi.json"

# Building the document needs valid settings but never connects.
os.environ.setdefault("RXASSIST_DATABASE_URL", "postgresql+asyncpg://unused@localhost/unused")

if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(create_app().openapi(), indent=2) + "\n")
