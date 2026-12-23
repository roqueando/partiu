"""Mouser Electronics Search API adapter.

Implements the :class:`partiu.application.ports.SupplierCatalog` port using
only the standard library (``urllib.request`` + ``json``).  The Search API key
is sent as the ``apiKey`` query parameter, as required by Mouser.

Errors are translated into :class:`SupplierCatalogError` with user-safe
messages; the API key is never included in messages or logs.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from .. import __version__
from ..application.ports import SupplierCatalogError
from ..domain.sourcing import (
    PriceBreak,
    SupplierOffer,
    SupplierSearchResult,
)

MOUSER_API_BASE = "https://api.mouser.com/api/v1"

#: Mouser's published limit is ~30 calls/min; space requests ~2 s apart.
DEFAULT_MIN_INTERVAL = 2.0
DEFAULT_TIMEOUT = 15.0
DEFAULT_RECORDS = 20
MAX_RECORDS = 50


def resolve_api_key(
    settings: Any,
    environ: Mapping[str, str] | None = None,
) -> str:
    """Return the Mouser API key from ``MOUSER_API_KEY`` or user settings.

    The environment variable wins when non-empty (useful for development and
    CI); otherwise the key stored in ``settings.json`` is used.
    """
    env = os.environ if environ is None else environ
    env_key = str(env.get("MOUSER_API_KEY") or "").strip()
    if env_key:
        return env_key
    if settings is None:
        return ""
    return str(settings.get("mouser_api_key") or "").strip()


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _to_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        try:
            number = float(text)
        except ValueError:
            return None
        return int(number) if number.is_integer() else None


def _is_true(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return _text(value).lower() in {"true", "1", "yes"}


def _sanitize(message: str, secret: str) -> str:
    """Remove the API key from a message and cap its length."""
    text = message or ""
    if secret:
        text = text.replace(secret, "***")
    text = " ".join(text.split())
    return text[:300]


class MouserCatalog:
    """Search Mouser parts by part number or keyword."""

    def __init__(
        self,
        api_key: Callable[[], str] | str,
        *,
        base_url: str = MOUSER_API_BASE,
        timeout: float = DEFAULT_TIMEOUT,
        opener: Callable[..., Any] | None = None,
        min_interval: float = DEFAULT_MIN_INTERVAL,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._opener = opener or urllib.request.urlopen
        self._min_interval = max(0.0, min_interval)
        self._clock = clock
        self._sleep = sleep
        self._last_request_at: float | None = None

    # --------------------------------------------------------------- public

    def search_by_part_number(
        self, part_number: str, *, exact: bool = True
    ) -> SupplierSearchResult:
        text = (part_number or "").strip()
        if not text:
            raise SupplierCatalogError("Enter a part number to search.")
        payload = {
            "SearchByPartRequest": {
                "mouserPartNumber": text,
                "partSearchOptions": "Exact" if exact else "Contains",
            }
        }
        api_key = self._resolved_key()
        data = self._post("/search/partnumber", payload, api_key)
        return self._parse_response(data, api_key)

    def search_by_keyword(
        self,
        keyword: str,
        *,
        in_stock_only: bool = False,
        limit: int = DEFAULT_RECORDS,
        offset: int = 0,
    ) -> SupplierSearchResult:
        text = (keyword or "").strip()
        if not text:
            raise SupplierCatalogError("Enter a keyword to search.")
        try:
            records = int(limit)
        except (TypeError, ValueError):
            records = DEFAULT_RECORDS
        try:
            starting = int(offset)
        except (TypeError, ValueError):
            starting = 0
        records = max(1, min(records, MAX_RECORDS))
        starting = max(0, starting)
        payload = {
            "SearchByKeywordRequest": {
                "keyword": text,
                "records": records,
                "startingRecord": starting,
                "searchOptions": "InStock" if in_stock_only else "None",
            }
        }
        api_key = self._resolved_key()
        data = self._post("/search/keyword", payload, api_key)
        return self._parse_response(data, api_key)

    # -------------------------------------------------------------- request

    def _resolved_key(self) -> str:
        raw = self._api_key() if callable(self._api_key) else self._api_key
        key = str(raw or "").strip()
        if not key:
            raise SupplierCatalogError(
                "Mouser API key is not configured. Open 'API key…' and add your"
                " Search API key."
            )
        return key

    def _throttle(self) -> None:
        if self._min_interval <= 0:
            return
        now = self._clock()
        if self._last_request_at is not None:
            wait = self._min_interval - (now - self._last_request_at)
            if wait > 0:
                self._sleep(wait)
        self._last_request_at = self._clock()

    def _post(self, path: str, payload: dict[str, Any], api_key: str) -> Any:
        self._throttle()

        query = urllib.parse.urlencode({"apiKey": api_key})
        url = f"{self._base_url}{path}?{query}"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": f"Partiu/{__version__}",
            },
            method="POST",
        )

        try:
            with self._opener(request, timeout=self._timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise SupplierCatalogError(
                _http_error_message(exc, api_key)
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise SupplierCatalogError(
                "Could not reach Mouser. Check your internet connection and"
                " try again."
            ) from None

        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, AttributeError):
            raise SupplierCatalogError("Mouser returned an invalid response.") from None

    # ------------------------------------------------------------- response

    def _parse_response(self, data: Any, api_key: str) -> SupplierSearchResult:
        if not isinstance(data, dict):
            raise SupplierCatalogError("Mouser returned an unexpected response.")

        errors = data.get("Errors") or []
        if isinstance(errors, list) and errors:
            messages: list[str] = []
            for error in errors[:3]:
                if isinstance(error, dict):
                    message = error.get("Message") or error.get("Code") or ""
                else:
                    message = str(error)
                message = _sanitize(_text(message), api_key)
                if message:
                    messages.append(message)
            detail = "; ".join(messages) or "unknown error"
            raise SupplierCatalogError(f"Mouser API error: {detail}")

        results = data.get("SearchResults")
        if results is None:
            return SupplierSearchResult(total=0, offers=())
        if not isinstance(results, dict):
            raise SupplierCatalogError("Mouser returned an unexpected response.")

        raw_parts = results.get("Parts") or []
        if not isinstance(raw_parts, list):
            raw_parts = []
        offers = tuple(
            self._parse_part(part) for part in raw_parts if isinstance(part, dict)
        )
        total = _to_int(results.get("NumberOfResult"))
        if total is None:
            total = len(offers)
        return SupplierSearchResult(total=max(total, 0), offers=offers)

    @staticmethod
    def _parse_part(part: dict[str, Any]) -> SupplierOffer:
        breaks: list[PriceBreak] = []
        raw_breaks = part.get("PriceBreaks") or []
        if isinstance(raw_breaks, list):
            for raw in raw_breaks:
                if not isinstance(raw, dict):
                    continue
                quantity = _to_int(raw.get("Quantity")) or 0
                currency = _text(raw.get("Currency"))
                price = _text(raw.get("Price"))
                if not price:
                    raw_price = raw.get("RawPrice")
                    if isinstance(raw_price, (int, float)) and not isinstance(
                        raw_price, bool
                    ):
                        price = f"{currency} {raw_price:.4f}".strip()
                if not price and not quantity:
                    continue
                breaks.append(
                    PriceBreak(quantity=quantity, price=price, currency=currency)
                )
        breaks.sort(key=lambda item: item.quantity)

        attributes: list[tuple[str, str]] = []
        raw_attributes = part.get("ProductAttributes") or []
        if isinstance(raw_attributes, list):
            for raw in raw_attributes:
                if not isinstance(raw, dict):
                    continue
                name = _text(raw.get("AttributeName"))
                value = _text(raw.get("AttributeValue"))
                if name:
                    attributes.append((name, value))

        return SupplierOffer(
            supplier_part_number=_text(part.get("MouserPartNumber")),
            manufacturer_part_number=_text(part.get("ManufacturerPartNumber")),
            manufacturer=_text(part.get("Manufacturer"))
            or _text(part.get("ActualMfrName")),
            description=_text(part.get("Description")),
            category=_text(part.get("Category")),
            datasheet_url=_text(part.get("DataSheetUrl")),
            product_url=_text(part.get("ProductDetailUrl")),
            availability=_text(part.get("Availability")),
            in_stock=_to_int(part.get("AvailabilityInStock")),
            min_qty=_text(part.get("Min")),
            order_multiple=_text(part.get("Mult")),
            lifecycle_status=_text(part.get("LifecycleStatus")),
            discontinued=_is_true(part.get("IsDiscontinued")),
            suggested_replacement=_text(part.get("SuggestedReplacement")),
            price_breaks=tuple(breaks),
            attributes=tuple(attributes),
        )


def _http_error_message(exc: urllib.error.HTTPError, api_key: str) -> str:
    status = getattr(exc, "code", None)

    detail: list[str] = []
    try:
        raw = exc.read()
        if raw:
            parsed = json.loads(raw.decode("utf-8", errors="replace"))
            errors = parsed.get("Errors") if isinstance(parsed, dict) else None
            if isinstance(errors, list):
                for error in errors[:3]:
                    if isinstance(error, dict):
                        message = error.get("Message") or error.get("Code") or ""
                    else:
                        message = str(error)
                    message = _sanitize(_text(message), api_key)
                    if message:
                        detail.append(message)
    except Exception:  # noqa: BLE001 - error body is best-effort diagnostics
        detail = []

    if status in (401, 403):
        return "Mouser rejected the API key. Check your Search API key."
    if status == 429:
        return "Mouser rate limit reached. Wait a moment and try again."
    if status in (400, 404) and detail:
        return "Mouser API error: " + "; ".join(detail)
    if isinstance(status, int) and status >= 500:
        return (
            f"Mouser is temporarily unavailable (HTTP {status})."
            " Try again later."
        )
    if detail:
        return "Mouser API error: " + "; ".join(detail)
    return f"Mouser request failed (HTTP {status})."
