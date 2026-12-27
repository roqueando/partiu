# Partiu

Offline component tracker — a **tkinter** desktop app backed by **SQLite** (no server).

Track:
- **Parts** (name, IPN, category, description, units, manufacturer, package, active, in-stock)
- **Stock Items** (part, quantity, location, serial, batch, status)
- **Stock Locations** (name, description, parent, path)
- **Component details** per part: photo, datasheet (PDF), pinout and electrical parameters

## Component detail view

Double-click a part (or select it and press **Details**) to open the detail window:

- **Photo** — add/change/remove a component image, or **take a photo** with a
  camera: a live-preview window lets you pick which camera to use and capture a
  frame for that component.
- **Datasheet** — attach a PDF and open it with the OS viewer.
- **Extract from datasheet** — parses the attached PDF and fills in manufacturer,
  package/size, the **pinout** table and the **electrical characteristics** table.
  Extracted values are editable.

PDF extraction is heuristic and header-driven: it recognises pin and electrical
characteristic tables by their column labels across common datasheet formats
(Texas Instruments, ST/onsemi, Infineon, …). It is best-effort — review the
extracted pins/parameters after importing.

When a PDF has **no text layer** (a scan), the app falls back to a **local OCR
model** (`rapidocr` + `onnxruntime`, PP-OCR ONNX, runs fully offline): pages are
rendered with `pypdfium2` and the same header-driven extractors run over the
recognised text. Pin numbers drawn inside a **graphical pinout diagram** (DIP /
SOIC / logic-diagram style) are recovered by a geometric parser that pairs each
number with its adjacent pin name — for both text-layer and OCR'd diagrams. The
OCR fallback runs in the background and can take a minute or more for a long
scanned datasheet.

## Import components

In the **Parts** view, click **Import…** and choose a `.csv` or `.xlsx` file.
Click **Template…** to download a ready-to-fill CSV template. The first row
must be a header row; columns are matched by name (case-insensitive,
underscores/punctuation ignored). Recognized headers:

| Field | Accepted headers |
|-------|------------------|
| name (required) | `name`, `part name`, `part_name`, `component`, `component name` |
| IPN | `ipn`, `internal part number`, `part number`, `pn`, `mpn` |
| category | `category`, `type`, `group` |
| description | `description`, `desc`, `notes` |
| units | `units`, `unit`, `uom` |
| manufacturer | `manufacturer`, `mfr`, `vendor`, `brand`, `make` |
| package | `package`, `case`, `footprint` |
| package size | `package size`, `package_size`, `case size` |
| active | `active`, `enabled` (`0`/`no`/`false` = inactive; blank = active) |

Rows with an empty `name` are skipped, and rows whose `name` already exists in
the database (case-insensitive) are skipped as duplicates. The import is
atomic: if anything fails, no rows are inserted.

## Storage drawers (gavetas)

Organize physical storage as a two-level hierarchy of **Stock Locations**:

1. Create a **Gaveteiro** (cabinet) as a top-level location with a short letter
   name, e.g. `A`.
2. Create each **Gaveta** (drawer) under it with a number name, e.g. `1`.

The drawer's **label** is the concatenation of both, e.g. `A1`. Assign stock
items to a drawer in **Stock Items**, then search a part name in **Parts** —
the **Locations** column shows which drawers hold it and how many, e.g.
`A1 ×3, B2 ×2`.

To list every part stored in a drawer or cabinet, type a `GA[...]` token in the
**Parts** search box:

- `GA[A1]` — all parts in drawer `A1`.
- `GA[A]` — all parts in cabinet `A` (i.e. every drawer under it).

You can combine it with free text, e.g. `GA[A1] resistor` narrows to parts
matching `resistor` in that drawer.

## Tools menu

A **Tools** menu (menu bar) hosts engineering tools that connect to the
inventory. Each tool is registered in `src/partiu/gui/tools/__init__.py`
(`TOOLS`); the menu is built from that registry, so adding a tool is a single
registration.

### Reparos

A repair workspace with three tabs, for annotating photos of a board under
repair and tracking the findings against your inventory:

1. **Análise e reconhecimento** — capture photos from a camera (default or
   microscope) or import an image file, then place numbered point markers on
   the image to label traces, CIs, components, etc. Markers can be edited,
   dragged and removed.
2. **Tabela de rótulos** — every label across the project's photos in one
   table, each with a status (**Bom / Ruim / Precisa testar**), a category and
   optional notes. A finding can be **linked to an inventory part** (search and
   pick), and **Abrir detalhes** opens that part's detail window in one click.
3. **…** — placeholder, to be designed later.

Repair projects are saved to the local database (`repair_project`,
`repair_photo`, `repair_annotation` tables); photos are stored under
`repairs/<project_id>/` next to the database.

### Flyback DCM calculator

Design a discontinuous-mode flyback converter from its operating parameters
(`Vin`, `Vin_max`, `Vout`, `Iout`, ripple, efficiency, duty cycle, switching
frequency). It computes the turns ratio (rounded up, as in the reference
project), the recalculated duty cycle, primary/secondary inductances and
currents, MOSFET and diode ratings, and the output capacitor — following the
equations in `M2A1_FC_Ini_II__ANEXO_1__Projeto.pdf` / `M2A1_calc_flyback.m`.

The dialog has three tabs:

1. **Flyback DCM** — the converter calculator above.
2. **Transformador HF** — high-frequency transformer design based on
   `M2A2_calc_transf.m`: core area product (`Ae·Aw`) and margin, air gap
   (total/side), primary/secondary turns (raw and rounded up), wire sizing
   (required area, parallel conductors, max conductor diameter for skin
   depth) and a window-area feasibility check (`Exec ≤ 1`). It consumes the
   converter results (D, Vin, currents, Pin, f, n) from tab 1, so calculate
   the converter first.

   Below the calculations, two reference tables extracted from
   `M2A2_FC_Ini_II__ANEXO_1__Projeto.pdf` are shown in their own tabs:

   - **Tabela 1 — Núcleos EE** (9 cores with `Ae`, `Aw`, `Ae·Aw`)
   - **Tabela 2 — Fios AWG** (AWG 10…41: diameters, areas, `Imax`)

   On **Calculate**, the recommended row of each table is selected and
   highlighted: the *smallest* core whose `Ae·Aw` covers the requirement
   (least material), and the *thickest* wire whose insulated diameter stays
   within the skin-effect limit `15/√f`.

3. **Montagem HF** — winding/assembly guide derived from tab 2
   (`transformer.winding_guide`): for the *recommended* wire (Tabela 2,
   skin criterion) it computes the primary/secondary **minimum wire area**
   (`IL_rms/Jmax`), the **parallel conductors to wind** — the larger of the
   area-based count (the reference method, `ceil(Awire/Aco_iso)`) and the
   count that keeps each conductor within the wire's `Imax` — plus the
   occupied areas, the window check and the per-conductor currents. A
   step-by-step winding list (turns, parallel strands, air gap, window
   occupancy) is rendered below, with warnings when the strand count grows
   beyond the area-based one, when the current density is exceeded or when
   the window does not fit.

Every result group has a **Find in inventory** button that opens the Parts
view pre-filtered with a suggested term (e.g. `MOSFET`, `diode`, `capacitor`,
`transformer`), so you can locate stocked components for the design.

#### Malha de controle (aba do Flyback DCM)

Quarta aba do calculador flyback. Projeta a compensadora (amplificador de erro)
da malha por **corrente de pico em DCM**, a partir do ponto de operação da aba 1
(`Pin`, `L1`, `fs`, `Vout`, `RL`, `C`):

- **Planta**: `Ipk = √(2·Pin/(L1·fs))`, ganho `Vout/(Ipk·Ri)`, polo da carga
  `fp = 1/(π·RL·C)` e zero do ESR `1/(2π·ESR·C)`.
- **Compensadoras**: Tipo I (integrador), Tipo II (integrador + 1 zero/polo de
  avanço) e Tipo III (integrador + 2 avanços). A tabela mostra a margem de fase
  obtida por cada tipo para o `fc` e a margem alvo informados.
- **Escolha**: *Recomendado* usa o tipo mais simples que atinge a margem alvo;
  você também pode forçar Tipo I, II ou III.
- **Componentes** (op-amp inversor, `Rin` informado): Tipo I e II (`Cf`, `Rf`,
  `Cp`). O Tipo III mostra só zeros e polos.

Premissas: DCM sem zero no semiplano direito (por isso o Tipo II costuma bastar),
`Ri` = ganho do sensor de corrente em V/A (`Rsense` × ganho do CS). Avisos são
mostrados para `fc > fsw/5`, `Ri·Ipk` acima de 2,5 V e componentes pouco práticos.
É um ponto de partida: confirme com simulação ou medição de Bode.

Domínio em `domain/engineering/control_loop.py`.

### Commercial values (E-Series)

Given any value, find the nearest **commercial E-Series value** (IEC 60063) for
a resistor, inductor or capacitor. Enter the value with an optional SI prefix
(`4.7k`, `100n`, `10µ`), pick the component type (Ω / H / F), and choose the
tolerance (20% … 0.1%) — the E-Series is derived automatically (E6/E12/E24/E48/
E96/E192), or you can select the series directly. The tool shows the nearest
value plus the next-lower and next-higher values with their % deviation, and a
**Find in inventory** button opens the Parts view pre-filtered by component
category (`resistor`, `inductor`, `capacitor`).

### Programador PIC10/12/16 (K150)

Programa (grava) microcontroladores **Microchip PIC10 / PIC12 / PIC16** usando um
programador **kitsrus K150** (o original, com firmware). A ferramenta fala o
protocolo do firmware do K150 (P014/P016/P018/P18A) pela porta serial virtual
(19200 8N1):

1. **Conectar** — escolha a porta COM do K150 e clique **Conectar** (mostra o
   protocolo e o tipo de firmware).
2. **Dispositivo** — escolha o PIC na lista (catálogo com core type, power
   sequence e erase mode por dispositivo).
3. **Abrir HEX…** — carregue o arquivo `.hex` gerado pelo MPLAB X / XC8 / SDCC.
4. **Operações** — **Detectar** (lê o device ID), **Verificar vazio**
   (blank-check), **Ler** (dump do chip; pode ser salvo de volta como HEX),
   **Verificar** (compara o chip com o HEX), **Gravar** (programa + verifica) e
   **Apagar**.

As operações rodam em segundo plano (a interface não trava) com log e barra de
progresso.

> **Firmware:** o firmware original do K150 (P016) só conhece os "core types"
> 0-10. **PIC10F2xx e PIC16F54/57/59 usam os cores 11/12**, disponíveis apenas no
> firmware **P018/P18A** — a ferramenta detecta o protocolo e avisa se o
> firmware for antigo demais para o dispositivo escolhido.

### Identificar transformador (flyback / AC)

Identifica um transformador a partir da **indutância medida de cada bobina**
(medidor LCR). Informe o número de bobinas (2 a 6), a indutância de cada uma e
qual é o **primário**; a ferramenta calcula, para a tensão de entrada `Vin`:

- **Relação de espiras** de cada bobina em relação ao primário (`Np : Ns`),
  com `N_i/N_p = √(L_i/L_p)` — vale porque `L ∝ N²` para bobinas no mesmo
  núcleo (assume acoplamento ≈ 1; a dispersão faz o valor real diferir um pouco).
- **Tensão** de cada bobina com `Vin` aplicada ao primário (sem carga).
- **Corrente máxima e potência** de cada bobina, se você informar o **AWG**
  do fio (usa a Tabela 2 de `transformer.py`). A potência máxima é o menor valor
  entre o primário e a soma dos secundários.
- **Tipo sugerido** pela indutância do primário: `≥ 100 mH` → trafo de rede
  (AC, núcleo de ferro); `≤ 10 mH` → flyback/HF (núcleo de ferrite com gap);
  entre os dois → indefinido. É só uma sugestão.

Domínio em `domain/engineering/transformer_id.py`; tela em
`gui/tools/transformer_id.py`.

### Mouser lookup

Search **Mouser Electronics** for prices, availability and datasheet links
(Tools → **Mouser lookup…**). Enter a part number (MPN) or switch the mode to
**Keyword** (optionally with **In stock only**). Results show MPN,
manufacturer, description, stock, first price break and lifecycle status; the
detail pane lists the offer data, the **price breaks** (quantity, unit price,
currency) and the part **attributes**, with buttons to **Open datasheet** and
**Open on Mouser** in the system browser. Keyword searches can page through
results with **Load more**.

The lookup is live and on demand only — Partiu stays offline until you press
**Search** (network calls run in a background thread, so the window stays
responsive). Prices/availability are not stored in the database.

To use it, create a **Search API** key while logged in to your Mouser
account: open <https://www.mouser.com/api-search/>, choose **Search API**
(not the Order/Cart API) and submit the request form — Mouser emails the key.
Save it under **API key…** in the lookup dialog (stored in
`settings.json`, file permissions `0600` on POSIX). The `MOUSER_API_KEY`
environment variable overrides the stored key when set. A missing key,
invalid key, network failure or rate limit is reported in the dialog status
line without affecting the rest of the app.

## Run (development)

```bash
poetry install
poetry run partiu
```

> **Fedora / Python 3.15:** `poetry install` can fail while compiling
> `numpy`/`pyclipper` (`fatal error: Python.h: No such file or directory`)
> because dependencies such as `onnxruntime` and `opencv-python` do not
> provide wheels for Python 3.15 yet. Use Python 3.13 for the project venv:
>
> ```bash
> sudo dnf install python3.13 python3.13-devel python3.13-tkinter
> poetry env use python3.13
> poetry install
> ```
>
> A uv-managed Python 3.13 with tkinter also works:
> `poetry env use ~/.local/share/uv/python/cpython-3.13-linux-x86_64-gnu/bin/python3.13`.

Data is stored in a per-user directory:
- macOS: `~/Library/Application Support/partiu/partiu.db`
- Windows: `%APPDATA%\partiu\partiu.db`
- Linux: `~/.local/share/partiu/partiu.db`

Attachments (photos, datasheets) live in `attachments/` next to the database.

Use **Export database…** in the sidebar to copy the database elsewhere.

## Architecture

The code is organized in four Clean Architecture layers under `src/partiu/`,
with dependencies pointing inward only:

- `domain/` — entities (part, stock item, stock location, repair) and pure
  engineering calculators (E-series, flyback, transformer, schematic, pinout).
  Zero third-party imports.
- `application/` — use cases and the abstract ports (`Protocol` interfaces) they
  depend on.
- `adapters/` — concrete implementations of the ports: SQLite repository,
  PDF/OCR datasheet extractors, spreadsheet importer, camera driver, Mouser
  Search API client, and config/paths persistence.
- `gui/` — tkinter presentation (views, widgets, dialogs, tools).

`main.py` is the composition root — the only place that wires concrete adapters
into the application. The dependency rule is enforced by an automated gate.

## Tests

```bash
poetry install --with dev
poetry run pytest            # dependency gate + unit + integration tests
poetry run pytest tests/unit # fast inner-layer tests (no display/DB/PDF)
```

The architecture gate (`tests/architecture/`) fails on any inward→outward import
(e.g. `domain/` importing `gui/`), reporting the file, layer and offending import.

## Dependencies

Runtime: `pdfplumber` (PDF table extraction), `pillow` (photo display) and
`openpyxl` (Excel import). Everything else is the Python standard library
(`tkinter`, `sqlite3`, `csv`).

## Build a distributable package

```bash
poetry install
python scripts/make_icons.py all   # gera partiu.ico + partiu.icns

# macOS -> Partiu.app, depois Partiu.dmg
poetry run python -m nuitka --standalone --macos-create-app-bundle \
  --macos-app-name=Partiu --macos-app-version="0.1.0" \
  --macos-signed-app-name=com.fabrykindustries.partiu --macos-app-icon=partiu.icns \
  --macos-app-protected-resource="NSCameraUsageDescription:Camera access for capturing component photos." \
  --output-folder-name=Partiu --output-filename=Partiu \
  --company-name="fabryk industries" --product-name="Partiu" \
  --file-version="0.1.0" --product-version="0.1.0" \
  --file-description="Offline component tracker" --copyright="2026 fabryk industries" \
  --enable-plugin=tk-inter --include-package=PIL --include-package=pdfplumber \
  --include-package=pdfminer --include-package=pypdfium2 --include-package=openpyxl \
  --include-package=onnxruntime --include-package=rapidocr --include-package=cv2 \
  --include-package-data=pdfminer --include-package-data=pypdfium2 \
  --include-package-data=rapidocr \
  --assume-yes-for-downloads run.py
mkdir -p dmg_stage && cp -R "Partiu.app" dmg_stage/ && ln -s /Applications dmg_stage/Applications
hdiutil create -volname "Partiu" -srcfolder dmg_stage -ov -format UDZO "Partiu.dmg"

# Windows -> dist\Partiu\Partiu.exe (Nuitka; requer MSVC — rode no VS Developer Command Prompt)
poetry run python -m nuitka --standalone --output-dir=dist --output-folder-name=Partiu \
  --windows-icon-from-ico=partiu.ico --windows-console-mode=disable \
  --company-name="fabryk industries" --product-name="Partiu" \
  --file-version="0.1.0" --product-version="0.1.0" \
  --file-description="Offline component tracker" --copyright="2026 fabryk industries" \
  --enable-plugin=tk-inter --include-package=PIL --include-package=pdfplumber \
  --include-package=pdfminer --include-package=pypdfium2 --include-package=openpyxl \
  --include-package=onnxruntime --include-package=rapidocr --include-package=cv2 \
  --include-package-data=pdfminer --include-package-data=pypdfium2 \
  --include-package-data=rapidocr \
  --output-filename=Partiu.exe --assume-yes-for-downloads run.py
# Windows -> Partiu-Setup.exe (instalador NSIS, pergunta Padrão ou Professional; requer NSIS)
"C:\Program Files (x86)\NSIS\makensis.exe" /DVERSION=0.1.0 "/DSOURCE_DIR=%CD%\dist\Partiu" \
  "/DICON_FILE=%CD%\partiu.ico" "/DOUTFILE=%CD%\Partiu-Setup.exe" installer\partiu.nsi

# Linux (Fedora) -> dist/Partiu-linux-x86_64.tar.gz (Nuitka standalone)
sudo dnf install python3.13 python3.13-devel python3.13-tkinter gcc patchelf
python3.13 -m venv .venv
.venv/bin/pip install . nuitka zstandard
PATH="$PWD/.venv/bin:$PATH" PYTHON="$PWD/.venv/bin/python" scripts/build_linux.sh
# extraia o tarball e rode: ./Partiu/Partiu
```

## Release artifacts

Creating a GitHub release triggers `.github/workflows/release.yml`, which builds and
attaches:

- `Partiu.dmg` (macOS, Apple Silicon)
- `Partiu-Setup.exe` (Windows NSIS installer). Na instalação, a página **Edição**
  permite escolher **Padrão** (pré-selecionada) ou **Professional**; a escolha
  fica em `edition.txt` ao lado do `Partiu.exe`.
- `Partiu-linux-x86_64.tar.gz` (Linux / Fedora x86_64, Nuitka standalone — extraia e rode `Partiu/Partiu`)

To test a build **without creating a release**, run the workflow manually
(Actions → Build Release → Run workflow). The built files are then uploaded as
runnable/downloadable artifacts instead of being attached to a release.

> **Not signed yet:** the artifacts are built with full metadata but **without
> code signing** (no certificate configured). Windows Defender may still warn,
> and macOS Gatekeeper shows an "unidentified developer" prompt until
> certificates are added — see **Code signing** below.

## Code signing

The workflow has signing steps ready, gated on secrets so they run only once
certificates are added:

- **Windows**: add secrets `WINDOWS_SIGNING_CERT` (base64 of the `.pfx`) and
  `WINDOWS_SIGNING_PASSWORD`. The step signs `Partiu-Setup.exe` with `signtool`.
- **macOS**: add a Developer ID certificate plus secrets `APPLE_ID`,
  `APPLE_TEAM_ID` and `APPLE_APP_SPECIFIC_PASSWORD` to sign and notarize the
  DMG.

Until then, builds are unsigned; a code-signing certificate (OV/EV for Windows,
Developer ID for macOS) is what removes the Defender / Gatekeeper warnings.

### Windows installer: "Error opening file for writing"

This error during install usually means the installer could not overwrite a
file because it is locked (a running copy of the app, or antivirus scanning)
or because it lacks permission. The build already installs **per-user**
(`--windows-installer-mode=user`, no admin/UAC needed). If it still happens:
close any running Partiu instance and retry — the underlying trigger is
typically the unsigned binary being scanned aggressively by antivirus, which
code signing resolves.
