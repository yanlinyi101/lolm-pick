# Shipping the app to TestFlight (no local Xcode needed)

The build runs on a GitHub-hosted **macOS runner** (Xcode is preinstalled there),
signs with **fastlane match**, and uploads to **TestFlight** via the App Store
Connect API. You never install Xcode locally. You only provide Apple credentials
once as repository secrets.

> Honesty note: this pipeline is syntax-checked but has **not** been run end-to-end
> here, because it requires *your* Apple Developer account. Treat the first run as a
> setup/debug pass — Apple's signing has many account-specific details.

## One-time Apple-side setup

1. **Apple Developer Program** — enroll ($99/yr) at developer.apple.com.
2. **Register your bundle id** in App Store Connect → Identifiers, e.g.
   `com.yourname.lolmpick`. Set the same value as the `PRODUCT_BUNDLE_IDENTIFIER`
   in `app/ios/Runner.xcodeproj` (currently `com.lolmpick.lolmpick`) and as the
   `BUNDLE_ID` secret below — all three must match.
3. **Create the app record** in App Store Connect → Apps → "+" using that bundle id.
4. **App Store Connect API key** — Users and Access → Integrations → Keys → "+"
   (Access: App Manager). Download the `.p8` once. Note the **Key ID** and **Issuer ID**.
5. **A private git repo for fastlane match** (e.g. a private `lolm-certs` repo on
   GitHub) — stores your encrypted signing certs/profiles. Create it empty.
6. **A GitHub Personal Access Token** with `repo` scope to let CI read that certs repo.

## Generate signing assets once (from any Mac, or the first CI run)

On a Mac with Ruby (no full Xcode project work needed):
```bash
cd app/ios
gem install fastlane
fastlane match appstore \
  --git_url https://github.com/yourname/lolm-certs.git \
  --app_identifier com.yourname.lolmpick \
  --api_key_path /path/to/AuthKey_XXXX.p8   # or follow prompts
```
This creates a distribution certificate + App Store provisioning profile and stores
them encrypted in `lolm-certs`. You'll choose a `MATCH_PASSWORD` here.

(If you have no Mac at all, set the `MATCH_READONLY` env to `false` on the first CI
run so the runner generates them — but generating from a clean Mac first is simpler.)

## Add GitHub repository secrets

Repo → Settings → Secrets and variables → Actions → New repository secret:

| Secret | Value |
|--------|-------|
| `BUNDLE_ID` | `com.yourname.lolmpick` (must match the project + App Store Connect) |
| `APPLE_TEAM_ID` | your 10-char Team ID (Membership page) |
| `ASC_KEY_ID` | the API Key ID from step 4 |
| `ASC_ISSUER_ID` | the Issuer ID from step 4 |
| `ASC_KEY_BASE64` | `base64 -i AuthKey_XXXX.p8` (the whole .p8, base64-encoded) |
| `MATCH_GIT_URL` | `https://github.com/yourname/lolm-certs.git` |
| `MATCH_PASSWORD` | the passphrase you chose during `match` |
| `MATCH_GIT_BASIC_AUTHORIZATION` | `base64 -i <(printf 'yourname:ghp_yourPAT')` |
| `API_BASE_URL` | your deployed backend URL, e.g. `https://lolm.yourhost.com` |

## Ship a build

- Push a tag: `git tag v0.1.0 && git push origin v0.1.0`, **or**
- Actions tab → "iOS TestFlight" → Run workflow.

The runner builds, signs, and uploads. After Apple finishes processing (a few
minutes), the build appears in **App Store Connect → TestFlight**. Add testers
(internal needs no review; external needs a quick Beta App Review). Testers install
via the **TestFlight app** on their iPhone — that is your downloadable test link.

## After it's live
- Point the app at your backend with the `API_BASE_URL` secret (already wired).
- Set up Back Tap on each tester's phone (see `DISTRIBUTE_IOS.md`).
- Bump the version in `app/pubspec.yaml` (`version: 0.1.0+1`) for new builds; the
  pipeline auto-increments the build number from the latest TestFlight build.
