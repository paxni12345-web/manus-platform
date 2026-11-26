# Sandboxed GUI desktop image (Xvfb, XFCE, AT-SPI, noVNC, LibreOffice, GIMP, Firefox, Thai IME/fonts)
FROM ubuntu:24.04

LABEL org.iris.variant="gui-desktop" org.iris.nonroot="true"

ENV DEBIAN_FRONTEND=noninteractive \
    DISPLAY=:99 \
    LANG=th_TH.UTF-8 \
    LC_ALL=th_TH.UTF-8 \
    GTK_IM_MODULE=ibus \
    QT_IM_MODULE=ibus \
    XMODIFIERS=@im=ibus

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    dbus-x11 \
    firefox \
    fonts-noto-core \
    fonts-thai-tlwg \
    gimp \
    ibus \
    ibus-libthai \
    libreoffice \
    locales \
    novnc \
    python3 \
    python3-gi \
    at-spi2-core \
    gir1.2-atspi-2.0 \
    supervisor \
    tesseract-ocr \
    tesseract-ocr-tha \
    websockify \
    x11vnc \
    xdotool \
    xfce4 \
    xfce4-terminal \
    xvfb \
    && locale-gen th_TH.UTF-8 en_US.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r sandbox && useradd -r -g sandbox -m -s /bin/bash sandbox \
    && mkdir -p /workspace /var/log/supervisor /var/run/supervisor \
    && chown -R sandbox:sandbox /workspace /var/log/supervisor /var/run/supervisor

COPY supervisord.conf /etc/supervisor/conf.d/gui-desktop.conf
COPY xstartup /home/sandbox/.vnc/xstartup
RUN chmod +x /home/sandbox/.vnc/xstartup \
    && chown -R sandbox:sandbox /home/sandbox/.vnc

WORKDIR /workspace
USER sandbox

EXPOSE 5900 6080 8090

CMD ["/usr/bin/supervisord", "-n", "-c", "/etc/supervisor/conf.d/gui-desktop.conf"]
