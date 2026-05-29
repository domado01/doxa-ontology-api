"""Adapter around the in-house DoXA SDK / service.

This is the single integration point. The rest of the app only knows that
`DoxaClient.parse(content, filename)` returns a raw dict that
`parser.normalize_doxa` understands.

To wire up the real DoXA:
  * REST mode -> set DOXA_MODE=rest and adjust `_parse_rest` (endpoint, auth).
  * SDK mode  -> set DOXA_MODE=sdk and fill in `_parse_sdk`.
"""

from __future__ import annotations

import httpx

from .config import Settings


class DoxaError(RuntimeError):
    """Raised when DoXA cannot parse a document or is misconfigured."""


class DoxaClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def parse(self, content: bytes, filename: str) -> dict:
        mode = self.settings.doxa_mode
        if mode == "rest":
            return await self._parse_rest(content, filename)
        if mode == "sdk":
            return self._parse_sdk(content, filename)
        raise DoxaError(
            f"DoxaClient.parse called with mode={mode!r}. "
            "Use the fallback parser, or set DOXA_MODE to 'rest' or 'sdk'."
        )

    async def _parse_rest(self, content: bytes, filename: str) -> dict:
        if not self.settings.doxa_base_url:
            raise DoxaError("DOXA_BASE_URL is not set but DOXA_MODE=rest.")

        # TODO: align the path, field name, and auth header with the real DoXA API.
        url = self.settings.doxa_base_url.rstrip("/") + "/parse"
        headers: dict[str, str] = {}
        if self.settings.doxa_api_key:
            headers["Authorization"] = f"Bearer {self.settings.doxa_api_key}"

        async with httpx.AsyncClient(timeout=self.settings.doxa_timeout) as client:
            resp = await client.post(
                url,
                headers=headers,
                files={"file": (filename, content)},
            )
        if resp.status_code >= 400:
            raise DoxaError(f"DoXA returned HTTP {resp.status_code}: {resp.text[:500]}")
        return resp.json()

    def _parse_sdk(self, content: bytes, filename: str) -> dict:
        # TODO: import and call the in-house DoXA SDK. Example shape:
        #
        #   from doxa import DocumentParser
        #   parser = DocumentParser(api_key=self.settings.doxa_api_key)
        #   result = parser.parse_bytes(content, filename=filename)
        #   return result.to_dict()
        #
        # The returned dict must be understood by parser.normalize_doxa().
        raise DoxaError(
            "DoXA SDK integration is not configured. "
            "Fill in DoxaClient._parse_sdk() with your SDK call."
        )
