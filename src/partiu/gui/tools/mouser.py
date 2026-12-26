"""Mouser lookup tool: search prices, availability and datasheet links."""

from __future__ import annotations

import os
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk
from typing import Any, Callable

from ..widgets import DataTable
from ...adapters.mouser import MouserCatalog, resolve_api_key
from ...adapters.persistence import UserSettings
from ...application.ports import SupplierCatalog, SupplierCatalogError
from ...application.use_cases.lookup_mouser import (
    MODE_KEYWORD,
    MODE_PART_NUMBER,
    search_supplier,
)
from ...domain.sourcing import SupplierOffer

_MODE_LABELS = ("Part number", "Keyword")
_MODE_BY_LABEL = {
    "Part number": MODE_PART_NUMBER,
    "Keyword": MODE_KEYWORD,
}

_RESULT_COLUMNS = [
    ("mpn", "MPN", 150),
    ("manufacturer", "Manufacturer", 130),
    ("description", "Description", 260),
    ("stock", "Stock", 90),
    ("price", "Price", 120),
    ("lifecycle", "Lifecycle", 120),
]

_PRICE_COLUMNS = [
    ("quantity", "Quantity", 90),
    ("price", "Unit price", 120),
    ("currency", "Currency", 80),
]

_ATTRIBUTE_COLUMNS = [
    ("name", "Attribute", 220),
    ("value", "Value", 280),
]

_DETAIL_FIELDS = [
    ("mpn", "MPN"),
    ("mouser_pn", "Mouser PN"),
    ("manufacturer", "Manufacturer"),
    ("description", "Description"),
    ("category", "Category"),
    ("stock", "Stock"),
    ("moq", "Min / mult"),
    ("lifecycle", "Lifecycle"),
    ("replacement", "Replacement"),
]

_MOUSER_API_PAGE = "https://www.mouser.com/api-search/"


def _stock_text(offer: SupplierOffer) -> str:
    if offer.availability:
        return offer.availability
    if offer.in_stock is not None:
        return f"{offer.in_stock} in stock"
    return ""


def _lifecycle_text(offer: SupplierOffer) -> str:
    text = offer.lifecycle_status
    if offer.discontinued:
        text = f"{text} (discontinued)".strip()
    return text


def _first_price_text(offer: SupplierOffer) -> str:
    first = offer.first_price
    if first is None:
        return ""
    return f"{first.price} @{first.quantity}+"


class MouserLookupDialog(tk.Toplevel):
    """Search Mouser by part number or keyword (live, on demand)."""

    def __init__(
        self,
        master,
        catalog: SupplierCatalog,
        settings: Any,
    ) -> None:
        super().__init__(master)
        self._catalog = catalog
        self._settings = settings

        self.title("Mouser lookup")
        self.geometry("1080x700")
        self.minsize(860, 560)
        self.transient(master)

        self._query = tk.StringVar()
        self._mode = tk.StringVar(value=_MODE_LABELS[0])
        self._in_stock_only = tk.BooleanVar(value=False)
        self._status = tk.StringVar(
            value="Enter a part number or keyword to search Mouser."
        )

        self._offers: list[SupplierOffer] = []
        self._total = 0
        self._limit = 20
        self._loading = False
        self._request_id = 0
        self._selected_offer: SupplierOffer | None = None

        self._info_vars: dict[str, tk.StringVar] = {}
        self._build_ui()
        self._on_mode_change()
        self.grab_set()
        self._query_entry.focus_set()

    # ------------------------------------------------------------ UI building

    def _build_ui(self) -> None:
        body = ttk.Frame(self, padding=10)
        body.pack(fill="both", expand=True)

        controls = ttk.Frame(body)
        controls.pack(fill="x")

        ttk.Label(controls, text="Part number / keyword").pack(side="left")
        self._query_entry = ttk.Entry(
            controls, textvariable=self._query, width=36
        )
        self._query_entry.pack(side="left", padx=(6, 0))
        self._query_entry.bind("<Return>", lambda _event: self._search())

        self._mode_box = ttk.Combobox(
            controls,
            textvariable=self._mode,
            values=_MODE_LABELS,
            state="readonly",
            width=12,
        )
        self._mode_box.pack(side="left", padx=(6, 0))
        self._mode_box.bind("<<ComboboxSelected>>", self._on_mode_change)

        self._in_stock_check = ttk.Checkbutton(
            controls, text="In stock only", variable=self._in_stock_only
        )
        self._in_stock_check.pack(side="left", padx=(8, 0))

        self._search_button = ttk.Button(
            controls, text="Search", command=self._search
        )
        self._search_button.pack(side="left", padx=(6, 0))

        ttk.Button(
            controls, text="API key…", command=self._open_api_key
        ).pack(side="right")

        footer = ttk.Frame(body)
        footer.pack(side="bottom", fill="x", pady=(8, 0))

        self._status_label = ttk.Label(
            footer, textvariable=self._status, foreground="#555"
        )
        self._status_label.pack(side="left", fill="x", expand=True)

        ttk.Button(footer, text="Close", command=self.destroy).pack(side="right")
        self._load_more_button = ttk.Button(
            footer,
            text="Load more",
            command=self._load_more,
            state="disabled",
        )
        self._load_more_button.pack(side="right", padx=(0, 6))

        paned = ttk.Panedwindow(body, orient="vertical")
        paned.pack(fill="both", expand=True, pady=(8, 0))

        table_frame = ttk.Frame(paned)
        paned.add(table_frame, weight=3)
        self._table = DataTable(
            table_frame,
            columns=_RESULT_COLUMNS,
            on_activate=self._open_datasheet,
        )
        self._table.pack(fill="both", expand=True)
        self._table.tree.bind(
            "<<TreeviewSelect>>", lambda _event: self._on_select()
        )

        detail = ttk.Frame(paned, padding=(0, 6, 0, 0))
        paned.add(detail, weight=2)

        info = ttk.LabelFrame(detail, text="Offer", padding=8)
        info.pack(side="left", fill="both", expand=True, padx=(0, 8))

        for row, (key, label) in enumerate(_DETAIL_FIELDS):
            var = tk.StringVar(value="—")
            self._info_vars[key] = var
            ttk.Label(info, text=label).grid(
                row=row, column=0, sticky="nw", padx=(0, 8), pady=1
            )
            ttk.Label(
                info,
                textvariable=var,
                wraplength=340,
                justify="left",
            ).grid(row=row, column=1, sticky="w", pady=1)

        info.columnconfigure(1, weight=1)

        links = ttk.Frame(info)
        links.grid(row=len(_DETAIL_FIELDS), column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._datasheet_button = ttk.Button(
            links,
            text="Open datasheet",
            command=self._open_datasheet,
            state="disabled",
        )
        self._datasheet_button.pack(side="left")
        self._product_button = ttk.Button(
            links,
            text="Open on Mouser",
            command=self._open_product,
            state="disabled",
        )
        self._product_button.pack(side="left", padx=(6, 0))

        notebook = ttk.Notebook(detail)
        notebook.pack(side="left", fill="both", expand=True)

        price_tab = ttk.Frame(notebook, padding=4)
        self._price_table = DataTable(price_tab, columns=_PRICE_COLUMNS)
        self._price_table.pack(fill="both", expand=True)
        notebook.add(price_tab, text="Price breaks")

        attributes_tab = ttk.Frame(notebook, padding=4)
        self._attribute_table = DataTable(
            attributes_tab, columns=_ATTRIBUTE_COLUMNS
        )
        self._attribute_table.pack(fill="both", expand=True)
        notebook.add(attributes_tab, text="Attributes")

    # ----------------------------------------------------------------- search

    def _current_mode(self) -> str:
        return _MODE_BY_LABEL.get(self._mode.get(), MODE_PART_NUMBER)

    def _on_mode_change(self, _event: Any = None) -> None:
        state = "normal" if self._current_mode() == MODE_KEYWORD else "disabled"
        self._in_stock_check.configure(state=state)

    def _search(self) -> None:
        if self._loading:
            return
        query = self._query.get().strip()
        if not query:
            self._set_status(
                "Enter a part number or keyword to search.", error=True
            )
            return
        self._start_request(query, append=False)

    def _load_more(self) -> None:
        if self._loading:
            return
        query = self._query.get().strip()
        if not query or not self._offers:
            return
        self._start_request(query, append=True)

    def _start_request(self, query: str, *, append: bool) -> None:
        self._request_id += 1
        generation = self._request_id
        self._loading = True
        self._search_button.configure(state="disabled")
        self._load_more_button.configure(state="disabled")
        if not append:
            self._offers = []
            self._total = 0
            self._table.clear()
            self._clear_details()
        self._set_status("Searching Mouser…")

        mode = self._current_mode()
        in_stock = bool(self._in_stock_only.get())
        offset = len(self._offers) if append else 0
        threading.Thread(
            target=self._worker,
            args=(generation, query, mode, in_stock, offset, append),
            daemon=True,
        ).start()

    def _worker(
        self,
        generation: int,
        query: str,
        mode: str,
        in_stock: bool,
        offset: int,
        append: bool,
    ) -> None:
        try:
            result = search_supplier(
                self._catalog,
                query,
                mode=mode,
                in_stock_only=in_stock,
                limit=self._limit,
                offset=offset,
            )
        except SupplierCatalogError as exc:
            message = str(exc)
            self._safe_after(
                lambda g=generation, m=message: self._on_error(g, m)
            )
            return
        except Exception as exc:  # noqa: BLE001 - surface unexpected errors in UI
            message = str(exc) or type(exc).__name__
            self._safe_after(
                lambda g=generation, m=message: self._on_error(g, m)
            )
            return
        self._safe_after(
            lambda g=generation, r=result, a=append: self._on_result(g, r, a)
        )

    def _safe_after(self, fn: Callable[[], None]) -> None:
        try:
            if self.winfo_exists():
                self.after(0, fn)
        except Exception:  # noqa: BLE001 - window may be closed mid-request
            pass

    def _on_result(self, generation: int, result: Any, append: bool) -> None:
        if generation != self._request_id:
            return
        self._loading = False
        self._search_button.configure(state="normal")

        if append:
            self._offers.extend(result.offers)
            if not result.offers:
                self._total = len(self._offers)
            else:
                self._total = result.total
        else:
            self._offers = list(result.offers)
            self._total = result.total

        previous_index = self._table.selected_pk()
        self._table.set_rows(
            [self._row_for(index, offer) for index, offer in enumerate(self._offers)]
        )

        if not self._offers:
            self._load_more_button.configure(state="disabled")
            self._set_status("No results found.")
            return

        self._set_status(f"{len(self._offers)} of {self._total} result(s)")
        can_load_more = len(self._offers) < self._total
        self._load_more_button.configure(
            state="normal" if can_load_more else "disabled"
        )

        index = 0
        if append and previous_index is not None and 0 <= previous_index < len(self._offers):
            index = previous_index
        iid = str(index)
        self._table.tree.selection_set(iid)
        self._table.tree.focus(iid)
        self._table.tree.see(iid)
        self._show_offer(index)

    def _on_error(self, generation: int, message: str) -> None:
        if generation != self._request_id:
            return
        self._loading = False
        self._search_button.configure(state="normal")
        self._load_more_button.configure(state="disabled")
        self._set_status(f"Search failed: {message}", error=True)

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self._status.set(message)
        self._status_label.configure(foreground="#c00" if error else "#555")

    # ---------------------------------------------------------------- details

    @staticmethod
    def _row_for(index: int, offer: SupplierOffer) -> dict[str, Any]:
        return {
            "pk": index,
            "mpn": offer.manufacturer_part_number
            or offer.supplier_part_number,
            "manufacturer": offer.manufacturer,
            "description": offer.description,
            "stock": _stock_text(offer),
            "price": _first_price_text(offer),
            "lifecycle": _lifecycle_text(offer),
        }

    def _on_select(self) -> None:
        index = self._table.selected_pk()
        if index is None or not (0 <= index < len(self._offers)):
            self._clear_details()
            return
        self._show_offer(index)

    def _show_offer(self, index: int) -> None:
        offer = self._offers[index]
        self._selected_offer = offer

        self._info_vars["mpn"].set(offer.manufacturer_part_number or "—")
        self._info_vars["mouser_pn"].set(offer.supplier_part_number or "—")
        self._info_vars["manufacturer"].set(offer.manufacturer or "—")
        self._info_vars["description"].set(offer.description or "—")
        self._info_vars["category"].set(offer.category or "—")
        self._info_vars["stock"].set(_stock_text(offer) or "—")
        moq = " / ".join(
            value for value in (offer.min_qty, offer.order_multiple) if value
        )
        self._info_vars["moq"].set(moq or "—")
        self._info_vars["lifecycle"].set(_lifecycle_text(offer) or "—")
        self._info_vars["replacement"].set(
            offer.suggested_replacement or "—"
        )

        self._price_table.set_rows(
            [
                {
                    "pk": i,
                    "quantity": item.quantity,
                    "price": item.price,
                    "currency": item.currency,
                }
                for i, item in enumerate(offer.price_breaks)
            ]
        )
        self._attribute_table.set_rows(
            [
                {"pk": i, "name": name, "value": value}
                for i, (name, value) in enumerate(offer.attributes)
            ]
        )
        self._datasheet_button.configure(
            state="normal" if offer.datasheet_url else "disabled"
        )
        self._product_button.configure(
            state="normal" if offer.product_url else "disabled"
        )

    def _clear_details(self) -> None:
        self._selected_offer = None
        for var in self._info_vars.values():
            var.set("—")
        self._price_table.clear()
        self._attribute_table.clear()
        self._datasheet_button.configure(state="disabled")
        self._product_button.configure(state="disabled")

    # ---------------------------------------------------------------- actions

    def _open_datasheet(self) -> None:
        offer = self._selected_offer
        if offer is None or not offer.datasheet_url:
            self._set_status(
                "This result has no datasheet link.", error=True
            )
            return
        webbrowser.open(offer.datasheet_url)

    def _open_product(self) -> None:
        offer = self._selected_offer
        if offer is None or not offer.product_url:
            self._set_status(
                "This result has no Mouser product link.", error=True
            )
            return
        webbrowser.open(offer.product_url)

    def _open_api_key(self) -> None:
        dialog = MouserApiKeyDialog(self, self._settings)
        self.wait_window(dialog)
        if dialog.saved:
            self._set_status("Mouser API key updated.")
        try:
            if self.winfo_exists():
                self.grab_set()
        except tk.TclError:
            pass


class MouserApiKeyDialog(tk.Toplevel):
    """Configure the Mouser Search API key stored in ``settings.json``."""

    def __init__(self, master, settings: Any) -> None:
        super().__init__(master)
        self._settings = settings
        self.saved = False

        self.title("Mouser API key")
        self.resizable(False, False)
        self.transient(master)

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)

        ttk.Label(
            body, text="Mouser Search API key", font=("", 11, "bold")
        ).pack(anchor="w")

        ttk.Label(
            body,
            text=(
                "You only need the Search API key from Mouser (not the Order or\n"
                "Cart API key). On the Mouser API page, choose Search API,\n"
                "fill the request form and use the key you receive by email.\n"
                "The key is saved in settings.json. The MOUSER_API_KEY\n"
                "environment variable overrides the stored key when set."
            ),
            foreground="#555",
            justify="left",
        ).pack(anchor="w", pady=(4, 8))

        stored = str(self._settings.get("mouser_api_key", "") or "")
        self._key_var = tk.StringVar(value=stored)
        self._entry = ttk.Entry(
            body, textvariable=self._key_var, width=46, show="*"
        )
        self._entry.pack(fill="x")
        self._entry.bind("<Return>", lambda _event: self._save())

        if os.environ.get("MOUSER_API_KEY", "").strip():
            state = (
                "MOUSER_API_KEY is set in the environment and overrides the"
                " stored key."
            )
        elif stored:
            state = "A stored key is configured."
        else:
            state = "No API key configured."
        ttk.Label(
            body, text=state, foreground="#555", wraplength=420, justify="left"
        ).pack(anchor="w", pady=(6, 0))

        ttk.Button(
            body,
            text="Open Mouser API page",
            command=lambda: webbrowser.open(_MOUSER_API_PAGE),
        ).pack(anchor="w", pady=(8, 0))

        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(
            side="right"
        )
        ttk.Button(buttons, text="Save", command=self._save).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(buttons, text="Clear key", command=self._clear).pack(
            side="left"
        )

        self.bind("<Escape>", lambda _event: self.destroy())
        self.grab_set()
        self._entry.focus_set()

    def _save(self) -> None:
        self._settings.set("mouser_api_key", self._key_var.get().strip())
        self.saved = True
        self.destroy()

    def _clear(self) -> None:
        self._key_var.set("")
        self._settings.set("mouser_api_key", "")
        self.saved = True
        self.destroy()


def launch(
    master,
    db,
    search_inventory: Callable[[str], None] | None = None,
    open_part: Callable[[int], None] | None = None,
) -> None:
    """Open the Mouser lookup tool dialog.

    ``db``, ``search_inventory`` and ``open_part`` are accepted for a uniform
    tool signature but are unused.
    """
    settings = getattr(master, "settings", None)
    if settings is None:
        settings = UserSettings()
    catalog = getattr(master, "mouser", None)
    if catalog is None:
        catalog = MouserCatalog(api_key=lambda: resolve_api_key(settings))
    MouserLookupDialog(master, catalog, settings)
