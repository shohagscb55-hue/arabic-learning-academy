# Android app (`apps/mobile`)

Expo SDK 58, React Native 0.88, Expo Router. Bengali interface, Arabic always right-to-left. It talks to the
same API as the website: `https://<domain>/api/v1` with Bearer tokens.

## What it does

| Screen | |
|---|---|
| Login / register | tokens in the Android keystore (`expo-secure-store`); refresh tokens rotate; on sign-out the device's push token and the offline cache are removed |
| আজ (home) | streak, today's goal, next lesson, daily words, weak topics |
| কোর্স → course → lesson | the lesson's blocks (text, grammar, tips, words, phrases with regional forms, dialogues, revision, exercise) |
| Practice | one question at a time, graded on the server, Bengali feedback |
| সৌদি | phrasebook by the 14 situations |
| রিভিশন | today's due questions (spaced 1/2/4/8/16 days) |
| আরও | AI teacher (all 7 modes), daily reminder switch, sign-out |

- **Offline**: courses, lessons, Saudi phrases, culture topics, saved words and the dashboard are cached on
  the phone with their ETag. With a connection the app revalidates (`If-None-Match` → 304); without one it shows
  the cached copy with an "offline" banner. Answers and the AI teacher need a connection.
- **Audio**: stored recordings play from the server (`expo-audio`); otherwise the phone's Arabic voice
  (`expo-speech`, ar-SA).
- **Push**: daily study reminder (`send_study_reminders`, Expo push service). Registration needs an EAS
  build with `extra.eas.projectId` in `app.json`.
- **Deep links**: `https://<domain>/bn|en|ar/lessons/<id>`, `/courses/<slug>`, `/saudi`, and the
  `arabicacademy://` scheme open the matching screen (`src/app/+native-intent.tsx`). For verified Android App
  Links set `ANDROID_SHA256_FINGERPRINTS` on the website (served at `/.well-known/assetlinks.json`) and replace
  `arabicla.mehedihasan.digital` in `app.json` (set 2026-11-30).
- **Forced update**: on start-up the app reads `GET /api/v1/app/version/`; older than `APP_MIN_VERSION` →
  "update" screen.

## Develop and test

```bash
cd apps/mobile
npm install
npm run api:types      # types from docs/api/openapi.yaml (uses the website's openapi-typescript)
npm run typecheck
npm test               # Jest + React Native Testing Library
npx expo-doctor
npx expo start         # Expo Go / development build; the emulator reaches the dev backend at 10.0.2.2:8000
```

## Build (EAS)

Needs an Expo account (free tier works) and, for the store, a Google Play developer account.

```bash
npm install -g eas-cli
eas login
eas init                                   # writes extra.eas.projectId into app.json
eas build --platform android --profile preview      # installable APK for testing
eas build --platform android --profile production   # AAB for Google Play
eas credentials                            # shows the signing key's SHA-256 for ANDROID_SHA256_FINGERPRINTS
```

`eas.json` sets `EXPO_PUBLIC_API_URL` per profile — preview and production point to `https://arabicla.mehedihasan.digital/api/v1`.
UI flows for a device or emulator are in `.maestro/` (`maestro test .maestro`, with `MAESTRO_LOGIN` /
`MAESTRO_PASSWORD` of a test account).

## Not done yet

- No APK/AAB has been built: there is no Expo account or Android SDK on the development machine. Verified so
  far: TypeScript, 23 unit/component tests, expo-doctor 20/20, and a full Android JavaScript bundle
  (`npx expo export --platform android`). The Maestro flows have not been run.
- Not in the app yet: saved-word flashcards, YouTube, notes, page uploads, settings for profile/password
  (they stay on the website).

## Guest start

When the server has guest access on (`GUEST_ACCESS_ENABLED=1`), a fresh install signs itself in as an anonymous
guest (`POST /auth/guest/`) and opens the app directly; the "More" tab shows a note instead of the logout button.
When guest access is off (404), offline or throttled, the normal sign-in screen appears — it also has an
"অ্যাকাউন্ট ছাড়াই শুরু করুন" button. Guest progress lives in that account on that phone only.
