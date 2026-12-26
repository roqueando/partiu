"""Unit tests for the Mouser lookup feature (use cases + adapter, no network)."""

from __future__ import annotations

import io
import json
import os
import stat
import urllib.error
from pathlib import Path
from typing import Any

import pytest

from partiu.adapters.mouser import MouserCatalog, resolve_api_key
from partiu.adapters.persistence import UserSettings
from partiu.application.ports import SupplierCatalogError
from partiu.application.use_cases.lookup_mouser import (
    MODE_KEYWORD,
    MODE_PART_NUMBER,
    search_supplier,
)
from partiu.domain.sourcing import PriceBreak, SupplierOffer, SupplierSearchResult

API_KEY = "11111111-2222-3333-4444-555555555555"


class FakeSupplierCatalog:
    def __init__(self, result: SupplierSearchResult | None = None) -> None:
        self.result = result or SupplierSearchResult(total=0, offers=())
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.error: Exception | None = None

    def search_by_part_number(
        self, part_number: str, *, exact: bool = True
    ) -> SupplierSearchResult:
        self.calls.append(("partnumber", (part_number,), {"exact": exact}))
        if self.error is not None:
            raise self.error
        return self.result

    def search_by_keyword(
        self,
        keyword: str,
        *,
        in_stock_only: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> SupplierSearchResult:
        self.calls.append(
            (
                "keyword",
                (keyword,),
                {
                    "in_stock_only": in_stock_only,
                    "limit": limit,
                    "offset": offset,
                },
            )
        )
        if self.error is not None:
            raise self.error
        return self.result


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_exc: Any) -> None:
        return None

    def read(self) -> bytes:
        return self._body


class FakeOpener:
    def __init__(
        self,
        response: bytes | Exception | list[bytes | Exception],
    ) -> None:
        self._queue = response if isinstance(response, list) else [response]
        self.requests: list[Any] = []
        self.timeouts: list[float] = []

    def __call__(self, request: Any, *, timeout: float) -> FakeResponse:
        self.requests.append(request)
        self.timeouts.append(timeout)
        item = self._queue.pop(0) if len(self._queue) > 1 else self._queue[0]
        if isinstance(item, Exception):
            raise item
        return FakeResponse(item)


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value).encode("utf-8")


def _http_error(code: int, body: dict[str, Any] | bytes = b"") -> urllib.error.HTTPError:
    raw = body if isinstance(body, bytes) else _json_bytes(body)
    return urllib.error.HTTPError(
        "https://api.mouser.com/api/v1/search/keyword",
        code,
        "error",
        {},
        io.BytesIO(raw),
    )


# ------------------------------------------------------------------ use cases


def test_use_case_empty_query_rejected() -> None:
    catalog = FakeSupplierCatalog()
    with pytest.raises(ValueError):
        search_supplier(catalog, "   ")
    assert catalog.calls == []


def test_use_case_part_number_dispatch_and_trim() -> None:
    catalog = FakeSupplierCatalog()
    result = search_supplier(
        catalog, "  GRM155R71C104KA88D  ", mode=MODE_PART_NUMBER
    )
    assert result.total == 0
    assert catalog.calls == [
        ("partnumber", ("GRM155R71C104KA88D",), {"exact": True})
    ]


def test_use_case_keyword_dispatch_and_limits() -> None:
    catalog = FakeSupplierCatalog()
    search_supplier(
        catalog,
        "  100nF 0402 X7R ",
        mode=MODE_KEYWORD,
        in_stock_only=True,
        limit=500,
        offset=-3,
    )
    assert catalog.calls == [
        (
            "keyword",
            ("100nF 0402 X7R",),
            {"in_stock_only": True, "limit": 50, "offset": 0},
        )
    ]


def test_use_case_keyword_defaults_and_bad_paging() -> None:
    catalog = FakeSupplierCatalog()
    search_supplier(catalog, "NE555", mode=MODE_KEYWORD, limit="bad", offset="bad")
    assert catalog.calls[0][2] == {
        "in_stock_only": False,
        "limit": 20,
        "offset": 0,
    }


def test_use_case_unknown_mode_rejected() -> None:
    catalog = FakeSupplierCatalog()
    with pytest.raises(ValueError):
        search_supplier(catalog, "NE555", mode="bogus")


def test_use_case_propagates_catalog_error() -> None:
    catalog = FakeSupplierCatalog()
    catalog.error = SupplierCatalogError("key missing")
    with pytest.raises(SupplierCatalogError, match="key missing"):
        search_supplier(catalog, "NE555")


# ---------------------------------------------------------------- adapter core


def _sample_response() -> dict[str, Any]:
    return {
        "Errors": [],
        "SearchResults": {
            "NumberOfResult": 2,
            "Parts": [
                {
                    "MouserPartNumber": "595-NE555P",
                    "ManufacturerPartNumber": "NE555P",
                    "Manufacturer": "Texas Instruments",
                    "Description": "Timers & Support Products Precision Timer",
                    "Category": "Timers",
                    "DataSheetUrl": "https://www.ti.com/lit/ds/ne555.pdf",
                    "ProductDetailUrl": "https://www.mouser.com/ProductDetail/595-NE555P",
                    "Availability": "1,234 In Stock",
                    "AvailabilityInStock": "1234",
                    "Min": "1",
                    "Mult": "10",
                    "LifecycleStatus": "New Product",
                    "IsDiscontinued": "false",
                    "SuggestedReplacement": "",
                    "PriceBreaks": [
                        {"Quantity": 100, "Price": "0.10", "Currency": "USD"},
                        {"Quantity": 1, "Price": "0.25", "Currency": "USD"},
                    ],
                    "ProductAttributes": [
                        {"AttributeName": "Mounting Style", "AttributeValue": "Through Hole"}
                    ],
                },
                {
                    "MouserPartNumber": "595-NE555D",
                    "ManufacturerPartNumber": "NE555D",
                    "ActualMfrName": "TI",
                    "Description": "Precision Timer SOIC",
                    "AvailabilityInStock": 0,
                    "IsDiscontinued": "true",
                    "SuggestedReplacement": "595-NE555DR",
                    "PriceBreaks": [
                        {"Quantity": 1, "Price": "", "RawPrice": 0.5, "Currency": "USD"}
                    ],
                },
            ],
        },
    }


def _catalog(
    opener: FakeOpener,
    *,
    api_key: str = API_KEY,
    min_interval: float = 0.0,
    **kwargs: Any,
) -> MouserCatalog:
    return MouserCatalog(
        api_key=api_key,
        opener=opener,
        min_interval=min_interval,
        sleep=kwargs.pop("sleep", lambda _s: None),
        clock=kwargs.pop("clock", lambda: 0.0),
        **kwargs,
    )


def test_adapter_parses_part_number_search() -> None:
    opener = FakeOpener(_json_bytes(_sample_response()))
    catalog = _catalog(opener)

    result = catalog.search_by_part_number(" NE555P ")

    assert result.total == 2
    assert len(result.offers) == 2

    first = result.offers[0]
    assert isinstance(first, SupplierOffer)
    assert first.supplier_part_number == "595-NE555P"
    assert first.manufacturer_part_number == "NE555P"
    assert first.manufacturer == "Texas Instruments"
    assert first.description.startswith("Timers")
    assert first.category == "Timers"
    assert first.datasheet_url == "https://www.ti.com/lit/ds/ne555.pdf"
    assert first.product_url.endswith("595-NE555P")
    assert first.availability == "1,234 In Stock"
    assert first.in_stock == 1234
    assert first.min_qty == "1"
    assert first.order_multiple == "10"
    assert first.lifecycle_status == "New Product"
    assert first.discontinued is False
    assert first.price_breaks == (
        PriceBreak(quantity=1, price="0.25", currency="USD"),
        PriceBreak(quantity=100, price="0.10", currency="USD"),
    )
    assert first.first_price == PriceBreak(quantity=1, price="0.25", currency="USD")
    assert first.attributes == (("Mounting Style", "Through Hole"),)

    second = result.offers[1]
    assert second.manufacturer == "TI"
    assert second.in_stock == 0
    assert second.discontinued is True
    assert second.suggested_replacement == "595-NE555DR"
    assert second.price_breaks == (
        PriceBreak(quantity=1, price="USD 0.5000", currency="USD"),
    )
    assert second.first_price is not None

    request = opener.requests[0]
    assert request.full_url.startswith(
        "https://api.mouser.com/api/v1/search/partnumber?apiKey="
    )
    assert API_KEY in request.full_url
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(request.data) == {
        "SearchByPartRequest": {
            "mouserPartNumber": "NE555P",
            "partSearchOptions": "Exact",
        }
    }
    assert opener.timeouts == [15.0]


def test_adapter_keyword_search_payload() -> None:
    opener = FakeOpener(_json_bytes({"Errors": [], "SearchResults": None}))
    catalog = _catalog(opener)

    result = catalog.search_by_keyword(
        "100nF 0402", in_stock_only=True, limit=999, offset=-5
    )

    assert result.total == 0
    assert result.offers == ()
    request = opener.requests[0]
    assert request.full_url.split("?")[0] == (
        "https://api.mouser.com/api/v1/search/keyword"
    )
    assert json.loads(request.data) == {
        "SearchByKeywordRequest": {
            "keyword": "100nF 0402",
            "records": 50,
            "startingRecord": 0,
            "searchOptions": "InStock",
        }
    }


def test_adapter_requires_api_key_before_request() -> None:
    opener = FakeOpener(_json_bytes(_sample_response()))
    catalog = _catalog(opener, api_key="   ")

    with pytest.raises(SupplierCatalogError, match="not configured"):
        catalog.search_by_part_number("NE555P")
    assert opener.requests == []


def test_adapter_api_errors_and_key_masking() -> None:
    opener = FakeOpener(
        _json_bytes(
            {
                "Errors": [
                    {"Code": "TooMany", "Message": f"Invalid key {API_KEY}"}
                ]
            }
        )
    )
    catalog = _catalog(opener)

    with pytest.raises(SupplierCatalogError) as exc_info:
        catalog.search_by_keyword("NE555")
    message = str(exc_info.value)
    assert "Mouser API error" in message
    assert API_KEY not in message
    assert "***" in message


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, "rejected the API key"),
        (403, "rejected the API key"),
        (429, "rate limit"),
        (500, "temporarily unavailable"),
        (503, "temporarily unavailable"),
    ],
)
def test_adapter_http_error_mapping(status: int, expected: str) -> None:
    opener = FakeOpener(_http_error(status, {"Errors": [{"Message": "x"}]}))
    catalog = _catalog(opener)

    with pytest.raises(SupplierCatalogError, match=expected) as exc_info:
        catalog.search_by_keyword("NE555")
    assert API_KEY not in str(exc_info.value)


def test_adapter_http_error_without_json_body() -> None:
    opener = FakeOpener(_http_error(418, b"<html>teapot</html>"))
    catalog = _catalog(opener)

    with pytest.raises(SupplierCatalogError, match="HTTP 418"):
        catalog.search_by_keyword("NE555")


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.URLError("offline"),
        TimeoutError("timed out"),
        OSError("network down"),
    ],
)
def test_adapter_network_error_mapping(error: Exception) -> None:
    opener = FakeOpener(error)
    catalog = _catalog(opener)

    with pytest.raises(SupplierCatalogError, match="Could not reach Mouser"):
        catalog.search_by_part_number("NE555P")


def test_adapter_invalid_json_and_shape() -> None:
    catalog = _catalog(FakeOpener(b"<html>not json</html>"))
    with pytest.raises(SupplierCatalogError, match="invalid response"):
        catalog.search_by_keyword("NE555")

    catalog = _catalog(FakeOpener(_json_bytes({"SearchResults": []})))
    with pytest.raises(SupplierCatalogError, match="unexpected response"):
        catalog.search_by_keyword("NE555")


def test_adapter_throttles_between_requests() -> None:
    now = {"value": 10.0}
    sleeps: list[float] = []

    def clock() -> float:
        return now["value"]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now["value"] += seconds

    opener = FakeOpener(
        [
            _json_bytes({"Errors": [], "SearchResults": None}),
            _json_bytes({"Errors": [], "SearchResults": None}),
        ]
    )
    catalog = _catalog(opener, min_interval=2.0, clock=clock, sleep=sleep)

    catalog.search_by_keyword("a")
    assert sleeps == []
    now["value"] += 2.5
    catalog.search_by_keyword("b")
    assert sleeps == []
    # An immediate follow-up request waits out the rest of the interval.
    now["value"] += 0.5
    catalog.search_by_keyword("c")
    assert sleeps == [pytest.approx(1.5)]


# ------------------------------------------------------------ settings / key


def test_resolve_api_key_env_overrides_settings(tmp_path: Path) -> None:
    settings = UserSettings(tmp_path)
    settings.set("mouser_api_key", "stored-key")

    assert resolve_api_key(settings, {}) == "stored-key"
    assert resolve_api_key(settings, {"MOUSER_API_KEY": " env-key "}) == "env-key"
    assert resolve_api_key(None, {}) == ""
    assert resolve_api_key(settings, {"MOUSER_API_KEY": "  "}) == "stored-key"


def test_settings_file_is_private(tmp_path: Path) -> None:
    settings = UserSettings(tmp_path)
    settings.set("mouser_api_key", "secret")
    mode = stat.S_IMODE(os.stat(settings.path).st_mode)
    assert mode == 0o600
    reloaded = UserSettings(tmp_path)
    assert reloaded.get("mouser_api_key") == "secret"
