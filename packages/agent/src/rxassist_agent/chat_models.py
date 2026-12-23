"""The same model as for written answers, in the form that LangChain needs."""

from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from rxassist_core.config import Settings
from rxassist_core.generation import claude, gemini, gpt
from rxassist_core.generation.providers import ANTHROPIC, GOOGLE, OPENAI, company_of, key_for

# How each company is told to answer without asking for another tool.
NO_MORE_TOOLS: dict[Any, Any] = {ANTHROPIC: {"type": "none"}, OPENAI: "none", GOOGLE: "none"}


def create_model(settings: Settings) -> BaseChatModel | None:
    """Without a key, None. Never repeats a request, because each reservation stands for one."""
    name = settings.answer_model
    key = key_for(settings, name)
    if key is None:
        return None
    company = company_of(name)
    # Streaming keeps the connection alive while the model thinks.
    if company is OPENAI:
        return ChatOpenAI(
            model=name,
            api_key=key,
            max_completion_tokens=settings.answer_max_tokens,
            timeout=gpt.SILENCE_SECONDS,
            max_retries=0,
            streaming=True,
            use_responses_api=True,
            reasoning={"effort": settings.answer_effort},
            # As in gpt.py: nothing is kept, and nothing costs more than input. The model still
            # needs its earlier thoughts between two tools, so they travel along, encrypted.
            store=False,
            include=["reasoning.encrypted_content"],
            prompt_cache_options={"mode": "explicit"},
        )
    if company is GOOGLE:
        return ChatGoogleGenerativeAI(
            model=name,
            api_key=key,
            vertexai=False,
            max_tokens=settings.answer_max_tokens,
            timeout=gemini.SILENCE_SECONDS,
            # One attempt. Here 0 would mean "use the default", which is five.
            max_retries=1,
            streaming=True,
            thinking_level=settings.answer_effort,
        )
    return ChatAnthropic(
        model=name,
        api_key=key,
        max_tokens=settings.answer_max_tokens,
        timeout=claude.SILENCE_SECONDS,
        stop=None,
        max_retries=0,
        streaming=True,
        output_config={"effort": settings.answer_effort},
    )
