import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError

from .base import LLMMessage, LLMRequest, LLMResponse


@dataclass
class OpenAICompatibleConfig:
    base_url: str = ""
    api_key_env: str = "OPENAI_API_KEY"
    model: str = "gpt-4o-mini"
    timeout_seconds: int = 30


class OpenAICompatibleProvider:
    def __init__(self, config: Optional[OpenAICompatibleConfig] = None) -> None:
        self._config = config or OpenAICompatibleConfig()

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self._config.base_url:
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error="base_url_not_configured",
            )

        api_key = os.environ.get(self._config.api_key_env, "")
        if not api_key:
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error=f"api_key_missing:{self._config.api_key_env}",
            )

        try:
            import urllib.request

            messages = [
                {"role": m.role, "content": m.content}
                for m in request.messages
            ]

            body: Dict[str, Any] = {
                "model": self._config.model,
                "messages": messages,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens,
            }

            if request.response_format:
                if request.response_format == "json":
                    body["response_format"] = {"type": "json_object"}
                else:
                    body["response_format"] = {"type": request.response_format}

            data = json.dumps(body).encode("utf-8")

            url = f"{self._config.base_url.rstrip('/')}/chat/completions"
            req = urllib.request.Request(
                url,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
            )

            with urllib.request.urlopen(req, timeout=self._config.timeout_seconds) as resp:
                raw = json.loads(resp.read().decode("utf-8"))

            choices = raw.get("choices", [])
            if not choices:
                return LLMResponse(
                    content="",
                    raw=raw,
                    provider="openai_compatible",
                    model=self._config.model,
                    success=False,
                    error="empty_choices",
                )

            content = choices[0].get("message", {}).get("content", "")

            if not content.strip():
                return LLMResponse(
                    content="",
                    raw=raw,
                    provider="openai_compatible",
                    model=self._config.model,
                    success=False,
                    error="empty_content",
                )

            return LLMResponse(
                content=content,
                raw=raw,
                provider="openai_compatible",
                model=self._config.model,
                success=True,
            )

        except HTTPError as e:
            error_code = self._classify_http_error(e.code)
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error=error_code,
                raw={"http_status": e.code, "http_body": self._safe_read_http_error(e)},
            )

        except URLError as e:
            if "timed out" in str(e.reason).lower():
                error_code = "timeout"
            else:
                error_code = f"connection_error:{e.reason}"
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error=error_code,
            )

        except json.JSONDecodeError:
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error="invalid_json_response",
            )

        except TimeoutError:
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error="timeout",
            )

        except Exception as e:
            return LLMResponse(
                content="",
                provider="openai_compatible",
                model=self._config.model,
                success=False,
                error=f"unexpected:{type(e).__name__}",
            )

    @staticmethod
    def _classify_http_error(status_code: int) -> str:
        mapping = {
            401: "http_401_invalid_api_key",
            403: "http_403_forbidden",
            429: "http_429_rate_limited",
        }
        if status_code in mapping:
            return mapping[status_code]
        if 500 <= status_code <= 599:
            return f"http_{status_code}_server_error"
        return f"http_{status_code}_error"

    @staticmethod
    def _safe_read_http_error(error: HTTPError) -> str:
        try:
            return error.read().decode("utf-8", errors="replace")[:500]
        except Exception:
            return ""
