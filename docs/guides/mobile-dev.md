# Mobile Development Guide (Expo & EAS)

This guide covers setting up the local development environment for the Manus mobile app (`apps/mobile`) using Expo SDK, React Native, and EAS Build/Submit.

## 1. Prerequisites

- **Node.js 22+** and **pnpm 10.6.5+**
- **Expo CLI / EAS CLI**:
  ```bash
  pnpm --filter @manus/mobile exec expo --version
  npm install -g eas-cli
  ```
- **iOS (macOS only)**: Xcode 16+ with iOS Simulator and CocoaPods.
- **Android**: Android Studio with SDK 34+ and an Android Virtual Device (AVD) or physical device over USB debugging.
- **Maestro CLI** (for mobile E2E flows in `apps/mobile/e2e`):
  ```bash
  curl -fsSL "https://get.maestro.mobile.dev" | bash
  ```

## 2. Environment Configuration

1. Install workspace dependencies from the repository root:
   ```bash
   pnpm install
   ```
2. Configure API endpoint variables in `apps/mobile/.env.local` (or export before starting Metro):
   - `EXPO_PUBLIC_API_URL=http://localhost:8000` (use your LAN IP or `10.0.2.2:8000` on Android emulator)
   - `EXPO_PUBLIC_SSE_URL=http://localhost:8000`

## 3. Running Locally

```bash
# Start Metro bundler
pnpm --filter @manus/mobile start

# Launch on iOS Simulator or Android Emulator
pnpm --filter @manus/mobile ios
pnpm --filter @manus/mobile android
```

## 4. Typecheck, Lint & Testing

```bash
pnpm --filter @manus/mobile typecheck
pnpm --filter @manus/mobile lint
pnpm --filter @manus/mobile test
```

## 5. Building with EAS

Build profiles (`development`, `preview`, `production`) are defined in `apps/mobile/eas.json` and app metadata in `apps/mobile/app.json`:

```bash
cd apps/mobile
eas build --profile development --platform ios
eas build --profile preview --platform android
eas build --profile production --platform all
```

## 6. Push Notifications & Deep Links

- **Deep links**: Configured under `expo.scheme` (`manus`) in `apps/mobile/app.json`.
- **Push notifications**: Register Expo push tokens via `POST /v1/notifications/devices` and verify delivery in the staging environment before `eas submit`.
