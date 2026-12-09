"""Reusable Google Gemini API service with structured JSON parsing and graceful error handling."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Type, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from config import Config

TModel = TypeVar("TModel", bound=BaseModel)

_STRIP_SCHEMA_KEYS = {
    "$defs",
    "title",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minItems",
    "maxItems",
    "default",
}


class GeminiServiceError(Exception):
    """Raised when live Gemini generation fails due to configuration, API, rate limit, or invalid JSON."""


class GeminiService:
    """Thin, resilient wrapper over google-genai for structured agent communication."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        fallback_model: str | None = None,
        force_demo: bool = False,
    ) -> None:
        self.api_key = (api_key if api_key is not None else Config.GEMINI_API_KEY).strip()
        self.model_name = (model_name or Config.GEMINI_MODEL).strip() or "gemini-3.5-flash-lite"
        raw_fallback = (
            fallback_model if fallback_model is not None else Config.GEMINI_FALLBACK_MODEL
        ).strip()
        self.fallback_models: list[str] = [
            m.strip() for m in raw_fallback.split(",") if m.strip() and m.strip() != self.model_name
        ]
        self.force_demo = force_demo
        self.last_model_used: str = self.model_name
        self._client: genai.Client | None = None

    @property
    def is_demo_mode(self) -> bool:
        """Return True when forced or when no valid API key is available."""
        if self.force_demo:
            return True
        forced = os.getenv("DEMO_MODE", str(Config.DEMO_MODE_FORCED)).strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        if forced:
            return True
        if not self.api_key:
            return True
        placeholder_prefixes = ("your_", "replace_", "example", "demo_")
        return self.api_key.lower().startswith(placeholder_prefixes)

    def _get_client(self) -> genai.Client:
        if self._client is None:
            if self.is_demo_mode:
                raise GeminiServiceError(
                    "Gemini client cannot be initialized in Demo Mode because GEMINI_API_KEY is missing."
                )
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(
                    retry_options=types.HttpRetryOptions(attempts=2)
                ),
            )
        return self._client

    @staticmethod
    def build_clean_json_schema(schema_cls: Type[BaseModel]) -> dict[str, Any]:
        """Inline $defs and strip heavy bounds so Gemini grammar compilation never overflows state limits."""
        raw_schema = schema_cls.model_json_schema()
        defs = raw_schema.get("$defs", {})

        def _simplify(node: Any) -> Any:
            if isinstance(node, list):
                return [_simplify(item) for item in node]
            if not isinstance(node, dict):
                return node
            if "$ref" in node:
                ref_name = str(node["$ref"]).split("/")[-1]
                target = dict(defs.get(ref_name, {}))
                return _simplify(target)

            cleaned: dict[str, Any] = {}
            for key, val in node.items():
                if key in _STRIP_SCHEMA_KEYS:
                    continue
                if key == "properties" and isinstance(val, dict):
                    cleaned[key] = {prop_name: _simplify(prop_schema) for prop_name, prop_schema in val.items()}
                elif key == "items":
                    cleaned[key] = _simplify(val)
                else:
                    cleaned[key] = _simplify(val)
            return cleaned

        return _simplify(raw_schema)

    @staticmethod
    def extract_json_text(raw_text: str) -> str:
        """Strip optional markdown code fences and isolate the JSON payload."""
        text = (raw_text or "").strip()
        if not text:
            raise GeminiServiceError("Gemini returned an empty response.")

        fenced_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
        if fenced_match:
            text = fenced_match.group(1).strip()

        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            text = text[first_brace : last_brace + 1]
        return text

    @staticmethod
    def _parse_retry_delay_seconds(error_text: str) -> float | None:
        match = re.search(
            r"retrydelay['\":\s]+([0-9]+(?:\.[0-9]+)?)(ms|s|m|h)",
            error_text or "",
            flags=re.IGNORECASE,
        )
        if not match:
            return None
        val = float(match.group(1))
        unit = match.group(2).lower()
        if unit == "ms":
            return val / 1000.0
        if unit == "s":
            return val
        if unit == "m":
            return val * 60.0
        if unit == "h":
            return val * 3600.0
        return None

    @classmethod
    def _is_daily_quota_exhausted(cls, error_text: str) -> bool:
        low = (error_text or "").lower()
        if "requestsperday" in low or "per day limit" in low:
            return True
        delay_sec = cls._parse_retry_delay_seconds(error_text)
        return delay_sec is not None and delay_sec > 90.0

    def _call_structured_for_model(
        self,
        *,
        model_id: str,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        clean_schema: dict[str, Any],
        temperature: float,
        max_retries: int,
    ) -> TModel:
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_json_schema=clean_schema,
            temperature=temperature,
        )

        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=user_prompt,
                    config=config,
                )
                raw_text = response.text or ""
                cleaned_json = self.extract_json_text(raw_text)
                parsed_dict = json.loads(cleaned_json)
                validated = response_schema.model_validate(parsed_dict)
                self.last_model_used = model_id
                return validated

            except genai_errors.ClientError as exc:
                last_error = exc
                status_code = getattr(exc, "code", None)
                err_msg = str(exc)

                if status_code == 429:
                    if self._is_daily_quota_exhausted(err_msg):
                        raise GeminiServiceError(
                            f"Gemini API daily quota exceeded for {model_id} (HTTP 429). "
                            "Wait for quota reset, try another model, or switch to Demo Mode."
                        ) from exc
                    if attempt < max_retries:
                        suggested = self._parse_retry_delay_seconds(err_msg)
                        wait_sec = min(suggested + 0.5, 18.0) if suggested else (2.5 * (attempt + 1))
                        time.sleep(wait_sec)
                        continue
                    raise GeminiServiceError(
                        f"Gemini API rate limit exceeded for {model_id} (HTTP 429). Please wait briefly and try again."
                    ) from exc

                if status_code in (400, 401, 403):
                    raise GeminiServiceError(
                        f"Gemini authentication or request error (HTTP {status_code}): {exc}"
                    ) from exc

                raise GeminiServiceError(f"Gemini client error: {exc}") from exc

            except genai_errors.ServerError as exc:
                last_error = exc
                if attempt < max_retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise GeminiServiceError(f"Gemini service temporarily unavailable: {exc}") from exc

            except (json.JSONDecodeError, ValidationError, GeminiServiceError) as exc:
                last_error = exc
                if attempt < max_retries:
                    time.sleep(0.5)
                    continue
                raise GeminiServiceError(
                    f"AI response failed structured JSON validation ({type(exc).__name__}): {exc}"
                ) from exc

            except Exception as exc:
                raise GeminiServiceError(f"Unexpected Gemini error: {exc}") from exc

        raise GeminiServiceError(f"Gemini request failed after retries: {last_error}")

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[TModel],
        temperature: float = 0.35,
        max_retries: int = 2,
    ) -> TModel:
        """Call Gemini with clean JSON schema, retry transient 429 RPM bursts, and fall back to live alternate models on 429."""
        clean_schema = self.build_clean_json_schema(response_schema)
        models_to_try = [self.model_name, *self.fallback_models]
        last_err: GeminiServiceError | None = None

        for idx, model_id in enumerate(models_to_try):
            try:
                return self._call_structured_for_model(
                    model_id=model_id,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_schema=response_schema,
                    clean_schema=clean_schema,
                    temperature=temperature,
                    max_retries=max_retries,
                )
            except GeminiServiceError as exc:
                last_err = exc
                if "HTTP 429" in str(exc) and idx < len(models_to_try) - 1:
                    continue
                raise

        raise last_err or GeminiServiceError("Gemini request failed.")

    def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> str:
        """Call Gemini for a concise prose response."""
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
        )
        try:
            response = client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=config,
            )
            text = (response.text or "").strip()
            if not text:
                raise GeminiServiceError("Gemini returned empty text.")
            return text
        except Exception as exc:
            raise GeminiServiceError(f"Gemini text generation failed: {exc}") from exc
