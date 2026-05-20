from __future__ import annotations

from typing import Any

from openai import APIError, OpenAI

from app.models import ModelConfig


class ModelClientFactory:
    def create(self, config: ModelConfig) -> OpenAI:
        return OpenAI(api_key=config.api_key, base_url=config.base_url)


class LLMGateway:
    def __init__(self, factory: ModelClientFactory | None = None) -> None:
        self.factory = factory or ModelClientFactory()

    def embed(self, texts: list[str], config: ModelConfig) -> list[list[float]]:
        client = self.factory.create(config)
        try:
            response = client.embeddings.create(model=config.embedding_model, input=texts)
        except APIError as exc:
            raise RuntimeError(f"Embedding request failed: {exc.message}") from exc
        return [item.embedding for item in response.data]

    def complete(self, prompt: str, config: ModelConfig, system_prompt: str) -> str:
        client = self.factory.create(config)
        try:
            response = client.chat.completions.create(
                model=config.chat_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
            )
        except APIError as exc:
            raise RuntimeError(f"Chat request failed: {exc.message}") from exc
        return response.choices[0].message.content or ""

    @staticmethod
    def redact_error(message: str) -> str:
        return message.replace("sk-", "sk-***")

    @staticmethod
    def config_preview(config: ModelConfig) -> dict[str, Any]:
        return {
            "provider": config.provider,
            "base_url": config.base_url,
            "chat_model": config.chat_model,
            "embedding_model": config.embedding_model,
        }
