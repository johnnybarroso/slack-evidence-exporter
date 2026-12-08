# Slack Evidence Exporter — Multiplatform

Flutter shared UI foundation for Android, iOS, Windows, macOS, Linux and Web. The existing Android Kotlin prototype and Windows Python exporter remain in the repository while platform capture engines are integrated incrementally.

## Build

Install Flutter stable and the platform SDKs, then:

```sh
cd multiplatform
flutter pub get
flutter run -d <device>
flutter build apk --release
flutter build web --release
```

Windows desktop builds must be run on Windows with Visual Studio's Desktop development with C++ workload:

```sh
flutter build windows --release
```

## Platform capability roadmap

- Android: native Kotlin AccessibilityService, Slack UI text extraction, persistent foreground notification with a `Capture Slack now` action, scoped local archive and export.
- iOS: investigate permitted capture mechanisms; Android accessibility scraping cannot be ported to iOS. Provide user-driven import/share-sheet capture where supported.
- Windows/macOS/Linux: authenticated browser capture module, local exports, SHA-256 manifest; preserve the current Windows Python exporter as a proven desktop capture path during migration.
- Web: evidence review/import/export UI; browser extension or approved Slack API integration required for capture beyond user-provided content.

## Evidence cautions

Capture is best-effort and depends on platform and Slack UI exposure. Do not describe it as a complete or authoritative Slack export. Preserve originals and document limitations. Hashes detect later file changes but do not independently prove authenticity or legal admissibility.
