"""
Unified LLM service supporting multiple providers.

Eliminates duplicate LLM client implementations across codebase.
Single source of truth for LLM interactions.

Replaces:
- LLMClient
- S3LLMClient
- NaiveRAGLLMClient
- OneShotLLMClient
- NShotLLMClient
"""

import re
import json
import time
import dotenv
import logging
from enum import Enum
from typing import List, Tuple, Optional, Union
from dataclasses import dataclass

from src._global.constants.models import ADGenerationModel

logger = logging.getLogger(__name__)


class LLMProvider(Enum):
    """Supported LLM providers."""

    GROQ = "groq"
    OPENAI = "openai"


@dataclass
class LLMConfig:
    """Configuration for LLM service."""

    provider: LLMProvider
    model: str
    temperature: float = 0.0
    max_tokens: int = 4096
    max_retries: int = 5
    initial_retry_delay: float = 1.0  # seconds


class LLMService:
    """
    Unified LLM service supporting multiple providers.

    Usage:
        config = LLMConfig(
            provider=LLMProvider.GROQ,
            model="llama-3.1-8b-instant",
            temperature=0.0
        )
        service = LLMService(config)
        response, time_ms = service.generate(messages)
    """

    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = self._initialize_client()

    def _initialize_client(self):
        """Initialize provider-specific client."""
        api_key = self._get_api_key()

        if self.config.provider == LLMProvider.GROQ:
            from groq import Groq

            return Groq(api_key=api_key)
        elif self.config.provider == LLMProvider.OPENAI:
            from openai import OpenAI

            return OpenAI(api_key=api_key)
        else:
            raise ValueError(f"Unsupported provider: {self.config.provider}")

    def _get_api_key(self) -> str:
        """Get API key for current provider."""
        key_name = f"{self.config.provider.value.upper()}_API_KEY"
        api_key = dotenv.get_key(key_to_get=key_name, dotenv_path=".env")

        if not api_key:
            raise ValueError(f"API key not found: {key_name}")

        return api_key

    def generate(
        self,
        prompt_or_messages: Union[str, List[dict]],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Tuple[str, float]:
        """
        Generate completion from prompt or messages.

        Backwards compatible: accepts both string prompt (like old clients)
        or list of messages (new style).

        Args:
            prompt_or_messages: Either a string prompt or list of message dicts
            system_prompt: Optional system prompt (only used if prompt is string)
            temperature: Override default temperature
            max_tokens: Override default max_tokens

        Returns:
            (response_text, time_ms)
        """
        # Handle backwards compatibility: string prompt -> messages
        if isinstance(prompt_or_messages, str):
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt_or_messages})
        else:
            messages = prompt_or_messages

        temp = temperature if temperature is not None else self.config.temperature
        tokens = max_tokens if max_tokens is not None else self.config.max_tokens

        start = time.time()

        # Retry logic with exponential backoff for rate limits
        last_exception = None
        for attempt in range(self.config.max_retries):
            try:
                if self.config.provider == LLMProvider.GROQ:
                    response = self._client.chat.completions.create(
                        model=self.config.model,
                        messages=messages,
                        temperature=temp,
                        max_completion_tokens=tokens,
                    )
                else:  # OpenAI
                    response = self._client.chat.completions.create(
                        model=self.config.model,
                        messages=messages,
                        temperature=temp,
                        max_tokens=tokens,
                    )

                text = response.choices[0].message.content.strip()
                elapsed_ms = (time.time() - start) * 1000

                return text, elapsed_ms

            except Exception as e:
                last_exception = e

                # Check if it's a retryable error (rate limit or service unavailable)
                is_retryable = False
                error_msg = ""

                if self.config.provider == LLMProvider.OPENAI:
                    from openai import RateLimitError, APIError, InternalServerError

                    if isinstance(e, RateLimitError):
                        is_retryable = True
                        error_msg = "Rate limit"
                    elif isinstance(e, (APIError, InternalServerError)):
                        is_retryable = True
                        error_msg = "API error"

                elif self.config.provider == LLMProvider.GROQ:
                    from groq import RateLimitError as GroqRateLimitError
                    from groq import InternalServerError as GroqInternalServerError

                    if isinstance(e, GroqRateLimitError):
                        is_retryable = True
                        error_msg = "Rate limit"
                    elif isinstance(e, GroqInternalServerError):
                        is_retryable = True
                        error_msg = "Service unavailable"

                if not is_retryable:
                    # Not a retryable error, don't retry
                    raise

                if attempt < self.config.max_retries - 1:
                    # Calculate exponential backoff delay
                    delay = self.config.initial_retry_delay * (2**attempt)
                    logger.warning(
                        f"{error_msg} hit (attempt {attempt + 1}/{self.config.max_retries}). "
                        f"Retrying in {delay:.1f}s..."
                    )
                    time.sleep(delay)
                else:
                    # Final attempt failed
                    logger.error(
                        f"{error_msg} exceeded after {self.config.max_retries} attempts"
                    )

        # All retries exhausted
        raise last_exception

    def generate_simple(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Tuple[str, float]:
        """
        Simplified generation interface for single prompt.

        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            temperature: Override default temperature
            max_tokens: Override default max_tokens

        Returns:
            (response_text, time_ms)
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        return self.generate(messages, temperature, max_tokens)

    def embed(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for texts.

        Note: Only OpenAI supported for now.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        if self.config.provider != LLMProvider.OPENAI:
            raise NotImplementedError(
                f"Embeddings not supported for {self.config.provider}"
            )

        # Retry logic with exponential backoff for rate limits
        last_exception = None
        for attempt in range(self.config.max_retries):
            try:
                response = self._client.embeddings.create(
                    model="text-embedding-3-small", input=texts
                )
                return [item.embedding for item in response.data]

            except Exception as e:
                last_exception = e

                # Check if it's a retryable error
                from openai import RateLimitError, APIError, InternalServerError

                is_retryable = isinstance(
                    e, (RateLimitError, APIError, InternalServerError)
                )
                error_msg = (
                    "Rate limit" if isinstance(e, RateLimitError) else "API error"
                )

                if not is_retryable:
                    # Not a retryable error, don't retry
                    raise

                if attempt < self.config.max_retries - 1:
                    # Calculate exponential backoff delay
                    delay = self.config.initial_retry_delay * (2**attempt)
                    logger.warning(
                        f"Embedding {error_msg.lower()} hit (attempt {attempt + 1}/{self.config.max_retries}). "
                        f"Retrying in {delay:.1f}s..."
                    )
                    time.sleep(delay)
                else:
                    # Final attempt failed
                    logger.error(
                        f"Embedding {error_msg.lower()} exceeded after {self.config.max_retries} attempts"
                    )

        # All retries exhausted
        raise last_exception

    @staticmethod
    def extract_code(response: str) -> str:
        """
        Extract Python code from markdown response.

        Args:
            response: LLM response potentially containing code blocks

        Returns:
            Extracted code or original response
        """
        # Try python-tagged code block
        match = re.search(r"```python\n(.*?)```", response, re.DOTALL)
        if match:
            return match.group(1).strip()

        # Try generic code block
        match = re.search(r"```\n(.*?)```", response, re.DOTALL)
        if match:
            return match.group(1).strip()

        # No code block found, return as-is
        return response.strip()

    @staticmethod
    def extract_json(response: str) -> Optional[dict]:
        """
        Extract JSON from markdown response.

        Args:
            response: LLM response potentially containing JSON

        Returns:
            Parsed JSON dict or None
        """
        # Try JSON code block
        match = re.search(r"```json\n(.*?)```", response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # Try plain JSON object
        match = re.search(r"\{.*\}", response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        return None

    @classmethod
    def from_model(
        cls, model: ADGenerationModel, temperature: float = 0.0, max_tokens: int = 4096
    ) -> "LLMService":
        """
        Factory method to create service from ADGenerationModel enum.

        Args:
            model: Model enum from constants
            temperature: Temperature for generation
            max_tokens: Max tokens for generation

        Returns:
            Configured LLMService instance
        """
        provider = LLMProvider.GROQ if model.is_groq_model() else LLMProvider.OPENAI
        config = LLMConfig(
            provider=provider,
            model=model.value,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return cls(config)
