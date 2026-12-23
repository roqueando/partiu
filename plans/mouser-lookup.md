# Plan: Mouser lookup (price, availability and datasheet)

## Context

Partiu is an offline tkinter + SQLite component tracker. Parts have a detail
window (`PartDetailView`) with editable info fields and a **Datasheet**
attachment that can be extracted with the existing PDF/OCR pipeline.

We want to look up a component on **Mouser Electronics** to see its **price
breaks, availability and datasheet link**. The app must remain offline-first:
network access happens only on an explicit user action, never in the
background, and failures on the network must not affect the rest of the app.

## Mouser Search API (verified against `api.mouser.com/api/docs/V1`)

- Base URL: `https://api.mouser.com/api/v1` — JSON over HTTPS.
- Auth: `Search API` key (UUID) passed as query parameter `?apiKey=<key>`.
  Key is requested from the user's Mouser account API portal.
- **Part number search**:
  `POST /api/v1/search/partnumber`
  ```json
  {"SearchByPartRequest": {
    "mouserPartNumber": "GRM155R71C104KA88D",
    "partSearchOptions": "Exact"
  }}
  ```
  `mouserPartNumber` accepts up to 10 pipe-separated part numbers and works
  with both Mouser and manufacturer part numbers.
  `partSearchOptions`: `Exact` | `BeginsWith` | `Contains`.
- **Keyword search**:
  `POST /api/v1/search/keyword`
  ```json
  {"SearchByKeywordRequest": {
    "keyword": "100nF 0402 X7R",
    "records": 20,
    "startingRecord": 0,
    "searchOptions": "None"
  }}
  ```
  `records`: up to 50; `startingRecord`: offset for paging;
  `searchOptions`: `None` | `Rohs` | `InStock` | `RohsAndInStock`.
- **Response**:
  `{"Errors": [...], "SearchResults": {"NumberOfResult": N, "Parts": [...]}}`.
- **Fields used**: `MouserPartNumber`, `ManufacturerPartNumber`,
  `Manufacturer`, `Description`, `Category`, `DataSheetUrl`,
  `ProductDetailUrl`, `Availability`, `AvailabilityInStock`,
  `LifecycleStatus`, `IsDiscontinued`, `SuggestedReplacement`, `Min`, `Mult`,
  `PriceBreaks[{Quantity, Price, RawPrice, Currency}]`,
  `ProductAttributes[{AttributeName, AttributeValue}]`.
- **Datasheet link**: `DataSheetUrl` points to a Mouser-hosted PDF and is
  opened in the system browser (no automated download/attachment in this
  version, since Mouser may block automated PDF downloads).
- **Rate limit**: Mouser publishes ~30 calls/min and ~1000/day. The adapter
  serialises requests and spaces them ~2 s apart; one explicit search is a
  single request.
- **No new runtime dependency**: use stdlib `urllib.request` + `json`
  (`requests` is only a transitive dependency today).

## UX (implemented)

### Entry point

**Tools menu only**: `Tool(id="mouser_lookup", label="Mouser lookup…")` in
`gui/tools/__init__.py` opens the standalone lookup dialog (no part context).

### Lookup dialog (`MouserLookupDialog`)

- **Top bar**: query entry, mode selector (`Part number` / `Keyword`),
  `In stock only` checkbox (enabled in keyword mode), `Search` button,
  `API key…` button, status label.
- **Results table** (`DataTable`): MPN, Manufacturer, Description, Stock,
  first price break, Lifecycle. Results are fetched in a background thread
  (`threading.Thread` + `widget.after`, same pattern as datasheet extraction)
  so the UI never blocks, with a request generation guard so stale responses
  are ignored. A **Load more** button uses `startingRecord` when
  `NumberOfResult` exceeds loaded rows.
- **Selected result detail pane**:
  - MPN, Mouser PN, manufacturer, description, category, availability /
    in-stock quantity, MOQ / multiple, lifecycle / discontinued / suggested
    replacement;
  - **Price breaks** table: Quantity, Unit price, Currency;
  - **Attributes** table (`ProductAttributes`);
  - actions: **Open on Mouser** (`ProductDetailUrl`), **Open datasheet**
    (`DataSheetUrl` in the system browser; double-clicking a result also opens
    its datasheet).
- **API key dialog** (`MouserApiKeyDialog`): masked entry, instructions and a
  link to the Mouser API page, Save / Clear, shows whether a stored key or the
  `MOUSER_API_KEY` override is configured.
- **Error states** with clear messages: missing key, invalid/unauthorized
  key, offline/timeout, rate limit (429), other HTTP errors, API `Errors[]`,
  invalid responses, no results.
- **No writes to the database**: prices/offers are live and session-only.

## Architecture (Clean Architecture rules)

### Domain — `src/partiu/domain/sourcing.py`

Frozen dataclasses (no third-party imports):

- `PriceBreak(quantity: int, price: str, currency: str)`
- `SupplierOffer(...)`: `supplier_part_number`, `manufacturer_part_number`,
  `manufacturer`, `description`, `category`, `datasheet_url`,
  `product_url`, `availability`, `in_stock: int | None`, `min_qty`,
  `order_multiple`, `lifecycle_status`, `discontinued: bool`,
  `suggested_replacement`, `price_breaks: list[PriceBreak]`,
  `attributes: list[tuple[str, str]]`.
- `SupplierSearchResult(total: int, offers: list[SupplierOffer])`.

### Application — ports + use cases

- `application/ports.py`: new `SupplierCatalog` protocol:
  ```python
  class SupplierCatalog(Protocol):
      def search_by_part_number(self, part_number: str, *, exact: bool = True) -> SupplierSearchResult: ...
      def search_by_keyword(self, keyword: str, *, in_stock_only: bool = False, limit: int = 20, offset: int = 0) -> SupplierSearchResult: ...
  ```
  Plus a `SupplierCatalogError` exception (user-safe message) raised by
  adapters for auth/network/rate-limit/API errors.
- `application/use_cases/lookup_mouser.py`:
  - `search_supplier(catalog, query, *, mode, in_stock_only=False, limit=20, offset=0)`
    validates the query, trims it, clamps paging values to the API limits,
    dispatches to part-number or keyword search and returns
    `SupplierSearchResult`.

### Adapter — `src/partiu/adapters/mouser.py`

`MouserCatalog` implementing `SupplierCatalog`:

- Stdlib `urllib.request` / `json`; `Content-Type: application/json`;
  configurable base URL and timeout (15 s).
- API key supplied as a callable/string by the composition root; a per-call
  lookup reads the latest key from settings.
- Maps Mouser JSON to `SupplierOffer` (lengths, prices, attributes, booleans
  such as `IsDiscontinued == "true"`); maps `Errors[]`, HTTP 401/403/429/5xx,
  `URLError` and timeout to `SupplierCatalogError` without leaking the API key.
- Simple monotonic throttle (~2 s minimum between requests); injectable
  transport/clock for tests (no real network in tests).

### Settings / key storage

- Key stored in the existing `settings.json` via `UserSettings`
  (`mouser_api_key`), file permissions tightened to `0600` on POSIX.
- Environment variable `MOUSER_API_KEY` overrides the stored key (useful for
  development/CI and avoids storing the key on disk).
- Key is never logged or shown in error messages/URLs.

### Composition root & wiring

- `main.py` builds `UserSettings(data_dir)` and `MouserCatalog(api_key=lambda:
  resolve_api_key(settings))` and passes them to `PartiuApp`, which exposes
  them to tools as ``master.settings`` / ``master.mouser``.
- `gui/tools/mouser.py` reads the catalog/settings from the master window
  (falling back to fresh defaults when absent).
- `gui/tools/__init__.py`: registers the standalone tool.

### Files

| File | Purpose |
|------|---------|
| `src/partiu/domain/sourcing.py` | offer/price dataclasses |
| `src/partiu/application/ports.py` | `SupplierCatalog` port + error |
| `src/partiu/application/use_cases/lookup_mouser.py` | `search_supplier` use case |
| `src/partiu/adapters/mouser.py` | Mouser HTTP adapter + `resolve_api_key` |
| `src/partiu/adapters/persistence.py` | `0600` permissions on `settings.json` save |
| `src/partiu/gui/tools/mouser.py` | lookup dialog + API key dialog + launcher |
| `src/partiu/gui/tools/__init__.py` | Tools menu entry |
| `src/partiu/main.py`, `src/partiu/gui/app.py` | composition/wiring |
| `tests/unit/test_mouser_lookup.py` | use-case + adapter + settings tests |
| `README.md` | document Mouser lookup, API key setup, offline behavior |

## Tests

- **Use cases** (fake catalog): empty query rejected; part-number vs keyword
  dispatch; `in_stock_only` / paging clamping; unknown mode; error
  propagation.
- **Adapter** (no network): fake opener captures URL/body/headers; fixture
  response parses offers, price breaks (sorted, `RawPrice` fallback),
  attributes, stock, booleans; API `Errors[]` / 401/403/429/5xx / invalid
  JSON / shape / network errors mapped; API key never appears in raised
  messages; throttling between requests.
- **Settings**: `MOUSER_API_KEY` overrides stored key; `settings.json` is
  saved with mode `0600` and round-trips.
- **Architecture gate**: passes unchanged (`domain` stays stdlib-only).
- **Manual smoke**: with `MOUSER_API_KEY` set, open Tools → Mouser lookup →
  search a known MPN → verify price breaks/availability/attributes → open
  product page and datasheet; verify missing/invalid key and offline errors
  are friendly.

## Out of scope (MVP)

- Cart/order submission and purchasing flows.
- Other distributors (DigiKey, LCSC, etc.).
- Storing price snapshots/history, currency conversion, taxes/freight.
- Batch/BOM lookup, automatic background refresh, product images.
- Downloading/attaching datasheets or editing part fields from the dialog
  (datasheet is just a link opened in the browser for now).

## Confirmed decisions

1. **Entry point**: Tools menu only (no button in the part detail window).
2. **Datasheet**: just the link to open/access the datasheet (in the system
   browser); no automatic download/attach in this version.
3. **API key storage**: `settings.json` (`0600` on POSIX) with
   `MOUSER_API_KEY` environment override.
4. **Prices**: live lookup only; nothing stored in SQLite.
