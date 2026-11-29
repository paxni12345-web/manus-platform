#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Manus Platform — Install Thai & Unicode Fonts in Sandbox Image (R15)
# ==============================================================================
# Installs system font packages plus Noto Sans Thai and Sarabun TTFs so PDF,
# PPTX, Matplotlib, and Chromium rendering never produce missing Thai glyphs.

FONT_DIR="/usr/local/share/fonts/thai"
mkdir -p "${FONT_DIR}"

if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y --no-install-recommends \
    fontconfig \
    fonts-noto-core \
    fonts-thai-tlwg \
    curl \
    ca-certificates
  rm -rf /var/lib/apt/lists/*
fi

download_font() {
  local filename="$1"
  local url="$2"
  local dest="${FONT_DIR}/${filename}"
  if [ -s "${dest}" ]; then
    return 0
  fi
  echo "[fonts] Fetching ${filename}..."
  if ! curl -fsSL --retry 3 --retry-delay 2 -o "${dest}.tmp" "${url}"; then
    rm -f "${dest}.tmp"
    echo "[fonts] WARN: Failed to download ${filename} from ${url}; relying on system Thai fonts." >&2
    return 0
  fi
  # Reject empty payloads and HTML error pages: a corrupt font makes
  # `fc-cache` drop the whole cache, which then hides packaged fonts too.
  local magic
  magic=$(od -An -tx1 -N4 "${dest}.tmp" | tr -d ' \n')
  case "${magic}" in
    00010000|4f54544f|74727565|74746366) mv "${dest}.tmp" "${dest}" ;;
    *)
      rm -f "${dest}.tmp"
      echo "[fonts] WARN: ${filename} is not a valid font (magic=${magic}); skipping." >&2
      return 0
      ;;
  esac
}

# Sarabun (OFL) — primary Thai document/report typeface
download_font "Sarabun-Regular.ttf" \
  "https://github.com/google/fonts/raw/main/ofl/sarabun/Sarabun-Regular.ttf"
download_font "Sarabun-Bold.ttf" \
  "https://github.com/google/fonts/raw/main/ofl/sarabun/Sarabun-Bold.ttf"

# Noto Sans Thai (OFL) — crisp UI/chart/PDF fallback
download_font "NotoSansThai-Regular.ttf" \
  "https://github.com/google/fonts/raw/main/ofl/notosansthai/NotoSansThai%5Bwdth%2Cwght%5D.ttf"

chmod 0755 "${FONT_DIR}"
find "${FONT_DIR}" -type f -name "*.ttf" -exec chmod 0644 {} +

fc-cache -f
thai_faces=$(fc-list :lang=th | wc -l)
if [ "${thai_faces}" -eq 0 ]; then
  # Some fontconfig builds do not tag the tlwg packages with a `th` lang, so
  # fall back to checking that Thai font files are actually installed.
  if ! find /usr/share/fonts "${FONT_DIR}" -type f \
      \( -iname '*thai*' -o -iname '*tlwg*' -o -iname '*sarabun*' \) | grep -q .; then
    echo "[fonts] ERROR: No Thai fonts installed!" >&2
    exit 1
  fi
  echo "[fonts] WARN: fc-list reported no :lang=th faces; Thai font files are present." >&2
fi
echo "[fonts] Thai font installation verified (fc-list :lang=th -> ${thai_faces} faces)."
