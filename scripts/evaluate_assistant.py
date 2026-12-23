"""Measure which tools the assistant chooses. Makes paid calls.

uv run python scripts/evaluate_assistant.py evaluation/questions-assistant.json --output out.json
"""

import asyncio

from rxassist_agent.assistant import Assistant
from rxassist_agent.chat_models import create_model
from rxassist_agent.evaluation import run
from rxassist_api.tools import open_tools
from rxassist_core.config import get_settings
from rxassist_core.services import open_services


async def main() -> None:
    settings = get_settings()
    async with (
        open_services(settings) as services,
        open_tools(settings, services.searcher) as server,
    ):
        assistant = Assistant(services.engine, server, settings, create_model(settings))
        await run(assistant, settings.answer_model)


if __name__ == "__main__":
    asyncio.run(main())
