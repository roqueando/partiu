"""Use case: search a supplier catalog (Mouser lookup tool)."""

from __future__ import annotations

from ..ports import SupplierCatalog
from ...domain.sourcing import SupplierSearchResult

#: Search modes accepted by :func:`search_supplier`.
MODE_PART_NUMBER = "partnumber"
MODE_KEYWORD = "keyword"
SEARCH_MODES = (MODE_PART_NUMBER, MODE_KEYWORD)

#: Mouser Search API maximum records per keyword request.
MAX_RECORDS = 50


def search_supplier(
    catalog: SupplierCatalog,
    query: str,
    *,
    mode: str = MODE_PART_NUMBER,
    in_stock_only: bool = False,
    limit: int = 20,
    offset: int = 0,
) -> SupplierSearchResult:
    """Search ``catalog`` by part number or keyword.

    Validates and trims the query, clamps paging values to the API limits and
    returns the normalized result from the port.  Adapter errors propagate as
    :class:`SupplierCatalogError`.
    """
    text = (query or "").strip()
    if not text:
        raise ValueError("Enter a part number or keyword to search.")

    if mode == MODE_PART_NUMBER:
        return catalog.search_by_part_number(text, exact=True)

    if mode == MODE_KEYWORD:
        try:
            limit_value = int(limit)
        except (TypeError, ValueError):
            limit_value = 20
        try:
            offset_value = int(offset)
        except (TypeError, ValueError):
            offset_value = 0
        limit_value = max(1, min(limit_value, MAX_RECORDS))
        offset_value = max(0, offset_value)
        return catalog.search_by_keyword(
            text,
            in_stock_only=bool(in_stock_only),
            limit=limit_value,
            offset=offset_value,
        )

    raise ValueError(f"Unknown search mode: {mode!r}")
