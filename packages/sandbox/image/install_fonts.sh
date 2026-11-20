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
  mv "${dest}.tmp" "${dest}"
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
if ! fc-list :lang=th | grep -q .; then
  echo "[fonts] ERROR: No Thai fonts registered in fontconfig!" >&2
  exit 1
fi
echo "[fonts] Thai font installation verified ($(fc-list :lang=th | wc -l) faces)."
