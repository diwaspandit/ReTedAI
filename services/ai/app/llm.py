import os

import httpx
from openai import AsyncOpenAI, OpenAIError
from pydantic import ValidationError

from .prompts import SYSTEM_PROMPT
from .schemas import AnalysisResult

OPENAI_TIMEOUT_SECONDS = 50
OPENAI_MAX_RETRIES = 0


class AnalysisProviderError(Exception):
    pass


async def call_llm(prompt: str) -> str:
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    async with httpx.AsyncClient(timeout=30) as client:
        if anthropic_key:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": anthropic_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
                    "max_tokens": 700,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            return response.json()["content"][0]["text"]

        if openai_key:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"authorization": f"Bearer {openai_key}"},
                json={
                    "model": os.getenv("OPENAI_MODEL", "gpt-5-mini"),
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]

    return "Local fallback: review the matched runbooks, verify recent changes, and collect service metrics before approving remediation."


async def call_openai_analysis(prompt: str) -> tuple[AnalysisResult, str]:
    """Return a validated analysis and the name of the model that produced it."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise AnalysisProviderError("OPENAI_API_KEY is not configured")

    model = os.getenv("OPENAI_MODEL", "gpt-5-mini")
    try:
        async with AsyncOpenAI(
            api_key=api_key,
            timeout=OPENAI_TIMEOUT_SECONDS,
            max_retries=OPENAI_MAX_RETRIES,
        ) as client:
            response = await client.responses.parse(
                model=model,
                instructions=SYSTEM_PROMPT,
                input=prompt,
                text_format=AnalysisResult,
                reasoning={"effort": "low"},
            )
    except (OpenAIError, ValidationError) as error:
        raise AnalysisProviderError(str(error)) from error

    if response.output_parsed is None:
        raise AnalysisProviderError("OpenAI returned no analysis")
    return response.output_parsed, model
