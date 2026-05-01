"""
LLM Client Abstraction Layer - The "Swappable Brain"

This module provides a unified interface for different LLM providers (MSTY, OpenAI, RunPod).
The active provider is determined by config.yaml, allowing hot-swapping without code changes.
"""

import json
import re
import os
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import httpx
import yaml


def load_config() -> Dict[str, Any]:
    """Load configuration from config.yaml"""
    config_path = os.path.join(os.path.dirname(__file__), "..", "config.yaml")
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Replace environment variables in config
    def replace_env_vars(obj):
        if isinstance(obj, dict):
            return {k: replace_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, str) and obj.startswith("${") and obj.endswith("}"):
            env_var = obj[2:-1]
            return os.getenv(env_var, obj)
        return obj

    return replace_env_vars(config)


def _normalize_json_numeric_ranges(text: str) -> str:
    normalized = text.replace("\u2013", "-").replace("\u2014", "-")
    range_pattern = re.compile(r'(:\s*)(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)')
    return range_pattern.sub(r'\1\2', normalized)


def _try_parse_json(text: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        normalized = _normalize_json_numeric_ranges(text)
        if normalized != text:
            try:
                return json.loads(normalized.strip())
            except json.JSONDecodeError:
                return None
        return None


def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """
    Extract JSON from text that may contain additional chatty content.

    This is critical for MSTY/Llama models that sometimes add explanatory text
    before or after the JSON object.

    Extraction strategies:
    1. Try to parse the entire text as JSON
    2. Extract content between first { and last }
    3. Extract content from markdown code blocks
    """
    # Strategy 1: Try direct parse
    direct = _try_parse_json(text)
    if direct is not None:
        return direct

    # Strategy 2: Extract between first { and last }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        json_str = text[start:end+1]
        extracted = _try_parse_json(json_str)
        if extracted is not None:
            return extracted

    # Strategy 3: Extract from markdown code blocks
    pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
    match = re.search(pattern, text, re.DOTALL)
    if match:
        extracted = _try_parse_json(match.group(1))
        if extracted is not None:
            return extracted

    return None


class LLMClient(ABC):
    """Abstract base class for all LLM providers"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_format: str = "json",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate a response from the LLM.

        Args:
            system_prompt: The system/instruction prompt
            user_prompt: The user's input
            response_format: Expected format ("json" or "text")
            temperature: Sampling temperature (None = use config default)
            max_tokens: Max tokens to generate (None = use config default)

        Returns:
            Dict containing the parsed response

        Raises:
            Exception if the request fails or JSON parsing fails
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the LLM provider is available and healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass


class MstyClient(LLMClient):
    """
    MSTY LLM Client (OpenAI-compatible API)

    MSTY exposes an OpenAI-compatible API endpoint (default: http://localhost:1234/v1)
    that allows us to interact with locally-hosted models.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.base_url = config.get('base_url', 'http://localhost:1234/v1')
        self.model = config.get('model', 'llama3.2:3b-instruct-q8_0')
        self.default_temperature = config.get('temperature', 0.7)
        self.default_max_tokens = config.get('max_tokens', 2048)
        # Increase timeout for local LLMs (connect=10s, read=120s, write=120s)
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=10.0, read=120.0, write=120.0, pool=10.0)
        )

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_format: str = "json",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate response using OpenAI-compatible API"""

        # Build messages array
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        # If JSON format is requested, enforce it in the system prompt
        if response_format == "json":
            messages[0]["content"] += "\n\nYou MUST respond with valid JSON only. No explanatory text."

        # Build request payload (OpenAI format)
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature or self.default_temperature,
            "max_tokens": max_tokens or self.default_max_tokens
        }

        try:
            response = await self.client.post(
                f"{self.base_url}/chat/completions",
                json=payload
            )
            response.raise_for_status()

            result = response.json()
            content = result['choices'][0]['message']['content']

            # If JSON format was requested, extract and validate it
            if response_format == "json":
                json_data = extract_json_from_text(content)
                if json_data is None:
                    raise ValueError(f"Failed to extract valid JSON from response: {content}")
                return json_data

            return {"content": content}

        except httpx.HTTPError as e:
            raise Exception(f"MSTY API request failed: {str(e)}")
        except (KeyError, IndexError) as e:
            raise Exception(f"Unexpected response format from MSTY: {str(e)}")

    async def health_check(self) -> bool:
        """Check if MSTY is running and accessible"""
        try:
            response = await self.client.get(f"{self.base_url}/models")
            return response.status_code == 200
        except Exception:
            return False


class OpenAIClient(LLMClient):
    """
    OpenAI Client (Future implementation)

    This will be implemented when we need cloud fallback functionality.
    """

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_format: str = "json",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        raise NotImplementedError("OpenAI client not yet implemented")

    async def health_check(self) -> bool:
        raise NotImplementedError("OpenAI client not yet implemented")


class RunPodClient(LLMClient):
    """
    RunPod Client (Future implementation)

    This will be implemented for self-hosted cloud deployments.
    """

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_format: str = "json",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        raise NotImplementedError("RunPod client not yet implemented")

    async def health_check(self) -> bool:
        raise NotImplementedError("RunPod client not yet implemented")


def get_llm_client() -> LLMClient:
    """
    Factory function to create the appropriate LLM client based on config.yaml

    This is the single entry point for getting an LLM client. The config file
    determines which provider is used, enabling hot-swapping without code changes.
    """
    config = load_config()
    provider = config['llm']['provider']

    if provider == "msty":
        return MstyClient(config['llm']['msty'])
    elif provider == "openai":
        return OpenAIClient(config['llm']['openai'])
    elif provider == "runpod":
        return RunPodClient(config['llm']['runpod'])
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")
