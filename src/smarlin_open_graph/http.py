from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any


class HttpError(RuntimeError):
    pass


JsonFetcher = Callable[[str, dict[str, Any]], dict[str, Any] | list[Any]]


class JsonHttpClient:
    def __init__(
        self,
        *,
        user_agent: str,
        timeout_seconds: float = 45,
        request_delay_seconds: float = 1,
        retries: int = 3,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.request_delay_seconds = request_delay_seconds
        self.retries = retries

    def get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any] | list[Any]:
        query = urllib.parse.urlencode(params, doseq=True)
        request = urllib.request.Request(
            f"{url}?{query}",
            headers={"User-Agent": self.user_agent, "Accept": "application/json"},
        )
        last_error: Exception | None = None
        for attempt in range(self.retries):
            try:
                if attempt:
                    time.sleep(self.request_delay_seconds * (2**attempt))
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                    return json.loads(response.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = exc
        raise HttpError(f"GET failed after {self.retries} attempts: {last_error}")

    def get_text(self, url: str) -> str:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,text/plain",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return response.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise HttpError(f"GET failed: {exc}") from exc

    def get_robots(self, url: str) -> str:
        parsed = urllib.parse.urlparse(url)
        return self.get_text(f"{parsed.scheme}://{parsed.netloc}/robots.txt")
