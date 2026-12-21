#!/usr/bin/env bash
# Build a self-contained Partiu bundle for Linux (Fedora) with Nuitka.
#
# Requires a Python (3.11-3.14) with tkinter, gcc, and patchelf. On Fedora:
#
#     sudo dnf install python3.13 python3.13-devel python3.13-tkinter gcc patchelf
#     python3.13 -m venv .venv
#     .venv/bin/pip install . nuitka zstandard
#     PYTHON=.venv/bin/python scripts/build_linux.sh
#
# The resulting tarball is written to dist/Partiu-linux-<arch>.tar.gz;
# extract it and run Partiu/Partiu.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
OUT_DIR="${1:-$ROOT/dist}"
ARCH="$(uname -m)"
ARTIFACT="Partiu-linux-${ARCH}.tar.gz"

if ! "$PYTHON" -c "import tkinter" >/dev/null 2>&1; then
  echo "error: '$PYTHON' cannot import tkinter; install the tkinter package for it (e.g. python3-tkinter)" >&2
  exit 1
fi

if ! command -v patchelf >/dev/null 2>&1; then
  echo "error: patchelf not found; install it (e.g. sudo dnf install patchelf)" >&2
  exit 1
fi

VERSION="$("$PYTHON" -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])")"
PY_MINOR="$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")"

echo "Building Partiu $VERSION for Linux ($ARCH) with Python $PY_MINOR"

BUILD_ROOT="$OUT_DIR/nuitka"
rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"

"$PYTHON" -m nuitka --standalone \
  --output-dir="$BUILD_ROOT" \
  --output-folder-name=Partiu \
  --output-filename=Partiu \
  --company-name="fabryk industries" \
  --product-name="Partiu" \
  --file-version="$VERSION" \
  --product-version="$VERSION" \
  --file-description="Offline component tracker" \
  --copyright="2026 fabryk industries" \
  --enable-plugin=tk-inter \
  --include-package=PIL \
  --include-package=pdfplumber \
  --include-package=pdfminer \
  --include-package=pypdfium2 \
  --include-package=openpyxl \
  --include-package=cv2 \
  --include-package=onnxruntime \
  --include-package=rapidocr \
  --include-package-data=pdfminer \
  --include-package-data=pypdfium2 \
  --include-package-data=rapidocr \
  --assume-yes-for-downloads \
  run.py

rm -rf "$OUT_DIR/stage"
mkdir -p "$OUT_DIR/stage"
cp -a "$BUILD_ROOT/Partiu.dist" "$OUT_DIR/stage/Partiu"
tar -C "$OUT_DIR/stage" -czf "$OUT_DIR/$ARTIFACT" Partiu
rm -rf "$OUT_DIR/stage"

echo "Created $OUT_DIR/$ARTIFACT"
ls -lh "$OUT_DIR/$ARTIFACT"
