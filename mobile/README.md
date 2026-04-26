# MacroShim — Android App

React Native (Expo) app that lets you:

1. **Take a photo of your food** — Gemini Vision analyses it and returns estimated macros.
2. **Review and edit** the macros before saving.
3. **Saves to fitbit-shim API** (your PostgreSQL backup) and automatically uploads to Fitbit.
4. **Retries failed uploads** — see job status in the History tab, tap "Retry Upload" if needed.

---

## Setup

### Prerequisites

- Node.js 20+
- [EAS CLI](https://docs.expo.dev/eas/): `npm install -g eas-cli`
- A running [fitbit-shim](../) backend
- A [Gemini API key](https://aistudio.google.com/app/apikey) (free tier works fine)

### Install

```bash
cd mobile
npm install
cp .env.example .env.local
# Fill in EXPO_PUBLIC_GEMINI_API_KEY and EXPO_PUBLIC_API_URL
```

### Run in dev (Expo Go or emulator)

```bash
npx expo start
# Press 'a' to open on Android emulator
```

### Build a sideloadable APK

```bash
# First time only — create an EAS account and link this project
eas login
eas build:configure

# Build APK (no Play Store needed)
eas build -p android --profile preview
```

EAS will give you a download link. Send it to your partner — they enable "Install from unknown sources" in Android settings and tap the APK.

---

## First-time flow (on the phone)

1. Open **MacroShim**
2. Tap **Connect Fitbit** — browser opens, log in and authorise
3. App deep-links back (`fitbitshim://auth?user_id=...`) and you're in
4. Tap **Take Photo** or **Choose from Gallery**
5. Gemini estimates macros — edit anything on the confirm screen
6. Tap **Save & Upload to Fitbit** — done ✅

---

## Environment variables

| Variable | Description |
|---|---|
| `EXPO_PUBLIC_GEMINI_API_KEY` | Gemini API key from Google AI Studio |
| `EXPO_PUBLIC_API_URL` | URL of your fitbit-shim backend |

For EAS cloud builds, add these as **EAS secrets** (not in the repo):
```bash
eas secret:create --scope project --name EXPO_PUBLIC_GEMINI_API_KEY --value "your_key"
eas secret:create --scope project --name EXPO_PUBLIC_API_URL --value "https://your-server.com"
```

---

## App structure

```
app/
  _layout.tsx         Root layout — deep link handler for OAuth callback
  confirm.tsx         Macro review + edit modal
  (tabs)/
    _layout.tsx       Bottom tab navigator
    index.tsx         Home — camera / gallery → Gemini analysis
    history.tsx       Food log history + upload job status
    settings.tsx      Account + API URL config

src/
  services/
    api.ts            fitbit-shim REST client
    gemini.ts         Gemini Vision macro parser
  store/
    user.ts           AsyncStorage: user_id persistence
  theme.ts            Design tokens
```
