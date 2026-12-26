"""Supplier catalog value objects (prices, availability, datasheet links).

Framework-free domain types returned by the ``SupplierCatalog`` port.  Adapters
translate vendor JSON (e.g. Mouser Search API) into these shapes at the
boundary.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PriceBreak:
    """One quantity/price tier returned by a supplier."""

    quantity: int
    price: str
    currency: str = ""


@dataclass(frozen=True)
class SupplierOffer:
    """A single supplier offer for a component."""

    supplier_part_number: str
    manufacturer_part_number: str
    manufacturer: str = ""
    description: str = ""
    category: str = ""
    datasheet_url: str = ""
    product_url: str = ""
    availability: str = ""
    in_stock: int | None = None
    min_qty: str = ""
    order_multiple: str = ""
    lifecycle_status: str = ""
    discontinued: bool = False
    suggested_replacement: str = ""
    price_breaks: tuple[PriceBreak, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()

    @property
    def first_price(self) -> PriceBreak | None:
        """Lowest-quantity price break, if any."""
        return self.price_breaks[0] if self.price_breaks else None


@dataclass(frozen=True)
class SupplierSearchResult:
    """A page of supplier offers plus the total number of matches."""

    total: int
    offers: tuple[SupplierOffer, ...] = field(default_factory=tuple)
