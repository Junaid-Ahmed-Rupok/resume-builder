# Seamline for Android

An Android app (APK) for Seamline. Out of the box it runs the offline resume builder that ships
inside the APK (`offline/builder`, shared with the Windows app): no internet, no account, resumes
stay on the phone, and **Save PDF** opens Android's print screen, where **Save as PDF** makes the
file. The phone's Back button leaves the editor first, then closes the app.

Once the website is online, the same app can open the website instead (see "Which website the app
opens" below). Then it adds what a phone user expects from an app:

- app icon and splash screen in Seamline's colours
- messages in English or Bangla, following the phone's language
- a clear "You're offline" screen that reloads by itself when the internet comes back
- pull down to refresh (turned off on editing pages, so typing is never lost)
- PDF and Word downloads saved to the phone's Downloads, with an Open button
- file picking for BibTeX imports
- other sites, email and phone links open in the phone's own apps
- stays signed in after the app is closed

Google sign-in is hidden inside the app, because Google blocks it in app windows. Email sign-in works.
The website knows it is inside the app from the word `SeamlineAndroid` in the browser's User-Agent
(`apps/core/context_processors.py`) and then loads `static/js/app-bridge.js` for downloads.

## Getting the APK

GitHub builds it for you; nothing to install on your computer.

1. Open the repository on GitHub > **Releases** (right-hand side).
2. Download `Seamline.apk` from the newest release, or use the direct link
   `https://github.com/Junaid-Ahmed-Rupok/resume-builder/releases/latest/download/Seamline.apk`.
3. On the phone, open the file and allow installing from this source when asked.

A new build runs by itself when `android/`, `offline/` or `desktop/` changes. To build by hand:
**Actions** > **Apps (Android and Windows)** > **Run workflow**. Each build is first installed and
used on an Android emulator; its screenshots are kept with the run under **Artifacts**.

## Which website the app opens

The address is built into the APK. With no address, the app runs the offline builder. Once the
website is online (Step 12 in `docs/deploy.md`) you can switch the app to it.

Once the site is live, either:

- **Settings** > **Secrets and variables** > **Actions** > **Variables** > **New repository variable**:
  name `SEAMLINE_SITE_URL`, value `https://your-domain.com`. Every build after that uses it; or
- type the address in the **Run workflow** box for a one-off build.

The address must start with `https://`.

## Signing key

Every APK must be signed, and an update only installs over an older copy if both have the same key.

- Now: builds use the **shared test key** in `app/signing/` (password `seamline-test`). It is fine for
  trying the app and sharing the APK, but it isn't secret, so don't use it for Google Play.
- Before Google Play or a public launch, make your own key on your computer (it never goes in Git or chat):

  ```powershell
  keytool -genkeypair -v -keystore seamline-release.jks -alias seamline -keyalg RSA -keysize 2048 -validity 10000
  [Convert]::ToBase64String([IO.File]::ReadAllBytes("seamline-release.jks")) | Set-Clipboard
  ```

  Then add four repository **secrets** (Settings > Secrets and variables > Actions > Secrets):
  `SEAMLINE_KEYSTORE_BASE64` (paste the clipboard), `SEAMLINE_KEYSTORE_PASSWORD`, `SEAMLINE_KEY_ALIAS`
  (`seamline`) and `SEAMLINE_KEY_PASSWORD`. Keep the `.jks` file and passwords backed up offline:
  without them you can never update the app on Google Play.

  Phones with a test-key build must uninstall it once before installing an own-key build.

## Building on your own computer (optional)

Needs Android Studio (or JDK 17 and the Android SDK).

```powershell
cd android
.\gradlew.bat assembleRelease -PseamlineUrl=https://your-domain.com
```

The APK lands in `app/build/outputs/apk/release/app-release.apk`.

## Before Google Play

- The app ID `com.seamline.app` can't change after the first upload. Change it in
  `app/build.gradle.kts` first if the product gets another name.
- Google Play wants an Android App Bundle: `.\gradlew.bat bundleRelease` gives
  `app/build/outputs/bundle/release/app-release.aab`.
- Your privacy policy page must be live, and payments for digital goods inside a Play app follow
  Google Play's billing rules. Check them before selling Premium in the app.
