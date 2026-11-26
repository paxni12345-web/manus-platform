#!/usr/bin/env bash
set -euo pipefail

AVD_NAME="${ANDROID_AVD_NAME:-pixel_api34}"
BOOT_TIMEOUT_S="${ANDROID_BOOT_TIMEOUT_S:-180}"

adb start-server

if ! command -v emulator >/dev/null 2>&1; then
  echo "Android emulator binary not installed in ${ANDROID_HOME}/emulator; keeping adb server ready." >&2
  exec tail -f /dev/null
fi

emulator -avd "${AVD_NAME}" \
  -no-window \
  -no-audio \
  -no-boot-anim \
  -gpu swiftshader_indirect \
  -memory "${ANDROID_EMU_MEMORY_MB:-2048}" \
  -cores "${ANDROID_EMU_CORES:-2}" &

EMU_PID=$!

adb wait-for-device

elapsed=0
while [ "${elapsed}" -lt "${BOOT_TIMEOUT_S}" ]; do
  boot_completed="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
  if [ "${boot_completed}" = "1" ]; then
    echo "Android emulator booted (${AVD_NAME})."
    break
  fi
  sleep 2
  elapsed=$((elapsed + 2))
done

if [ "${elapsed}" -ge "${BOOT_TIMEOUT_S}" ]; then
  echo "Timed out waiting for Android emulator boot after ${BOOT_TIMEOUT_S}s" >&2
  kill "${EMU_PID}" 2>/dev/null || true
  exit 1
fi

wait "${EMU_PID}"
