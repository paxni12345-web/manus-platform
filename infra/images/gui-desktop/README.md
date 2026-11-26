# GUI Desktop Sandbox Image (`gui-desktop`)

Non-root Linux desktop container for Manus GUI Agent execution with Xvfb, XFCE4, AT-SPI2 accessibility, x11vnc + noVNC takeover streaming, Thai locale/IME, and desktop applications.

## Build & Run

```bash
docker build -t manus/gui-desktop:latest infra/images/gui-desktop
docker run --rm -p 6080:6080 -p 5900:5900 manus/gui-desktop:latest
```

Verify non-root user and running processes:

```bash
docker exec <container_id> id
# uid=...(sandbox) gid=...(sandbox)
docker exec <container_id> supervisorctl -c /etc/supervisor/conf.d/gui-desktop.conf status
```

Open `http://localhost:6080/vnc.html` to view the live noVNC session during human takeover.

## Included Components & Limitations

- **Display & WM**: Xvfb (`1280x720x24`, `:99`) + XFCE4 + `xdotool` + AT-SPI2 (`at-spi2-core`, `python3-gi`).
- **Takeover Streaming**: `x11vnc` (port `5900`) + `noVNC`/`websockify` (port `6080`).
- **Thai I18n**: `th_TH.UTF-8` locale, `fonts-noto-core`, `fonts-thai-tlwg`, `ibus-libthai`, `tesseract-ocr-tha`.
- **Applications**: LibreOffice (Writer/Calc/Impress), GIMP, Firefox.
- **Limitations**: No hardware GPU acceleration (software rendering only); no audio output; container runs strictly as non-root `sandbox` user with no sudo privileges.

## Application Licenses

- **LibreOffice**: Mozilla Public License 2.0 (MPL-2.0)
- **GIMP**: GNU General Public License v3.0 (GPL-3.0)
- **Firefox**: Mozilla Public License 2.0 (MPL-2.0)
- **XFCE4**: GPL-2.0 / LGPL-2.0
- **noVNC**: MPL-2.0
- **Noto Fonts / Thai TLWG**: SIL Open Font License 1.1 (OFL-1.1) / GPL
