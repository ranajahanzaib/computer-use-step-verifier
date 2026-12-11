"""Small asynchronous SDK for integrating an existing agent loop."""

from __future__ import annotations

import urllib.error
import urllib.request
from typing import Any, cast

from .models import ActionIntent


class StepGuard:
    def __init__(self, base_url: str = "http://127.0.0.1:8000", timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def verify(self, action: ActionIntent) -> dict[str, Any]:
        import asyncio

        return await asyncio.to_thread(
            self._post, "/v1/actions/verify", action.model_dump(mode="json")
        )

    async def execute(self, permit: str) -> dict[str, Any]:
        import asyncio

        return await asyncio.to_thread(self._post, "/v1/actions/execute", {"permit": permit})

    def _post(self, route: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + route,
            data=__import__("json").dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return cast(dict[str, Any], __import__("json").loads(response.read()))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"StepGuard returned HTTP {exc.code}: {exc.read().decode()}"
            ) from exc
