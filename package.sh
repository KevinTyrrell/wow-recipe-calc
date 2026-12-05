#!/bin/bash
# package.sh — builds and zips a distributable release of WoW Recipe Calculator
# Usage: ./package.sh <version>  e.g.  ./package.sh 1.0.0

set -euo pipefail

# ── Constants ────────────────────────────────────────────────────────────────
APP_NAME="WoW Recipe Calculator"
EXE_NAME="wow-recipe-calc"
ENTRY="src/wow_recipe_calc/main.py"
ICON="res/icon-std-256.png"
SPEC_FILE="$EXE_NAME.spec"
DIST_DIR="dist"
BUILD_DIR="build"

# ── Validate args ─────────────────────────────────────────────────────────────
if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <version>  (e.g. $0 1.0.0)" >&2
    exit 1
fi
VERSION="$1"
ZIP_NAME="${EXE_NAME}-v${VERSION}.zip"

# ── Cleanup (always runs, even on failure) ────────────────────────────────────
cleanup() {
    rm -f "$SPEC_FILE"
    rm -rf "$DIST_DIR" "$BUILD_DIR"
	rm -rf "$APP_NAME"
	ding
}
trap cleanup EXIT

# ── Build ─────────────────────────────────────────────────────────────────────
echo "Building v${VERSION}..."
pyinstaller --onefile \
    --paths src \
	--add-data "src/wow_recipe_calc/view/styles:wow_recipe_calc/view/styles" \
    --icon "$ICON" \
    --name "$EXE_NAME" \
    "$ENTRY"

# ── Stage ─────────────────────────────────────────────────────────────────────
echo "Staging release..."
mkdir -p "$APP_NAME"
mv "$DIST_DIR/${EXE_NAME}.exe" "$APP_NAME/${EXE_NAME}.exe"
cp -r data/          "$APP_NAME/data"
cp -r res/           "$APP_NAME/res"
cp    README.md      "$APP_NAME/README.md"
cp    LICENSE        "$APP_NAME/LICENSE"

# ── Zip ───────────────────────────────────────────────────────────────────────
echo "Zipping to ${ZIP_NAME}..."
7z a "$ZIP_NAME" "$APP_NAME"
echo "Done: $ZIP_NAME"