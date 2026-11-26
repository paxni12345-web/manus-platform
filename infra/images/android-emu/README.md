# Android Emulator Sandbox Image (`android-emu`)

Non-root headless Android emulator container with KVM acceleration and `adb` for mobile GUI agent tasks.

## Hardware Requirements

- **KVM**: Host must expose `/dev/kvm` with nested virtualization enabled on cloud VMs (`--device /dev/kvm`).
- **CPU / RAM**: Minimum 2 vCPUs and 4 GB host RAM (2 GB allocated to AVD by default).
- **Disk / Image Size**: Base OS + `adb` + OpenJDK 17 is ~700 MB; adding Android SDK system images (API 34 x86_64) increases total image size to ~4–6 GB.

## Build & Run

```bash
docker build -t manus/android-emu:latest infra/images/android-emu
docker run --rm --device /dev/kvm -p 5554:5554 -p 5555:5555 manus/android-emu:latest
```

## Limitations

- Requires `/dev/kvm` for acceptable emulator speed; software-only QEMU fallback is not enabled by default.
- Runs as non-root `sandbox` user.
- Google Play Services / proprietary APKs are not bundled; test APKs must be sideloaded via `adb install`.
