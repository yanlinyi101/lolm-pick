# Building & Distributing the iOS App

The Flutter source is complete and unit-tested. Producing a **downloadable** app
requires tools and an account that only you can provide.

## Prerequisites (one-time)
1. **Xcode** (Mac App Store, ~15 GB), then: `sudo xcode-select -s /Applications/Xcode.app` and `xcodebuild -runFirstLaunch`.
2. **CocoaPods**: `sudo gem install cocoapods`.
3. **Apple Developer account** ($99/yr) — required to sign and distribute.

## Point the app at your backend
The app reads the backend URL from a compile-time define:
```bash
cd app
flutter run --dart-define=API_BASE_URL=https://your-backend-host        # on a simulator/device
```

## Run on a connected iPhone (developer build)
1. `cd app && flutter pub get`
2. Open `app/ios/Runner.xcworkspace` in Xcode, select your Team under Signing & Capabilities.
3. `flutter run --release --dart-define=API_BASE_URL=https://your-backend-host`

## Make it downloadable (TestFlight — recommended for friends/testers)
1. In Xcode set the bundle id (e.g. `com.lolmpick.app`) and Team.
2. `flutter build ipa --dart-define=API_BASE_URL=https://your-backend-host`
3. Upload `build/ios/ipa/*.ipa` via Xcode **Organizer** or Apple's **Transporter** app to App Store Connect.
4. Add testers in **TestFlight**; they install via the TestFlight app — this is the "downloadable" link.

## Wake-on-Back-Tap (user device setup)
iOS has no cross-app global hotkey. Use the built-in **Back Tap → Shortcut**:
1. Create a Shortcut "Open LOLM Pick" with the **Open URLs** action → `lolmpick://voice`.
2. Settings → Accessibility → Touch → **Back Tap** → Double Tap → that Shortcut.
Double-tapping the phone's back then opens the app straight into voice capture.

## Push (optional)
APNs requires the Apple Developer account's push key (.p8) configured in the
backend's `APNS_*` env vars and the app registered for remote notifications.
The app already works without push — recommendations show in-app immediately.
