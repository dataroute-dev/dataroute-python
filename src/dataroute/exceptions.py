"""Exceptions raised by the DataRoute Python SDK."""

from typing import Any, Dict, Optional


class DataRouteError(Exception):
    """Structured error returned by the DataRoute REST API."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        request_id: Optional[str] = None,
        code: Optional[str] = None,
        route: Optional[str] = None,
        retryable: bool = False,
        billing: Optional[Dict[str, Any]] = None,
        raw_body: str = "",
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.request_id = request_id
        self.code = code
        self.route = route
        self.retryable = retryable
        self.billing = billing
        self.raw_body = raw_body
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        parts = [f"HTTP {self.status_code}"]
        if self.code:
            parts.append(self.code)
        if self.request_id:
            parts.append(f"request_id={self.request_id}")
        prefix = ", ".join(parts)
        return f"DataRoute error ({prefix}): {self.message}"
