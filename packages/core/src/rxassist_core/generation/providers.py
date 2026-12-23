"""Which company a model belongs to, and which key it needs."""

from dataclasses import dataclass

from pydantic import SecretStr

from rxassist_core.config import Settings
from rxassist_core.generation import claude, gemini, gpt
from rxassist_core.generation.writer import Provider


@dataclass(frozen=True)
class Company:
    name: str
    # What people call its models.
    assistant: str
    key_name: str


ANTHROPIC = Company("Anthropic", "Claude", "RXASSIST_ANTHROPIC_API_KEY")
OPENAI = Company("OpenAI", "GPT", "RXASSIST_OPENAI_API_KEY")
GOOGLE = Company("Google", "Gemini", "RXASSIST_GOOGLE_API_KEY")


def company_of(model: str) -> Company:
    for prefix, company in (("claude-", ANTHROPIC), ("gpt-", OPENAI), ("gemini-", GOOGLE)):
        if model.startswith(prefix):
            return company
    raise ValueError(f"No known company makes {model}.")


def key_for(settings: Settings, model: str) -> SecretStr | None:
    """The key, or None if it is not set or empty."""
    keys = {
        ANTHROPIC: settings.anthropic_api_key,
        OPENAI: settings.openai_api_key,
        GOOGLE: settings.google_api_key,
    }
    return keys[company_of(model)] or None


def create_provider(settings: Settings, model: str | None = None) -> Provider | None:
    """The API for a model, or None without its key."""
    model = model or settings.answer_model
    secret = key_for(settings, model)
    if secret is None:
        return None
    key = secret.get_secret_value()
    company = company_of(model)
    if company is OPENAI:
        return gpt.Gpt(gpt.create_client(key))
    if company is GOOGLE:
        return gemini.Gemini(gemini.create_client(key))
    return claude.Claude(claude.create_client(key))
