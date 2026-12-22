# Vortex for iOS and macOS

Needs Xcode 27 and [XcodeGen](https://github.com/yonaskolb/XcodeGen) (`brew install xcodegen`). `project.yml` is the source of truth; the `.xcodeproj` is generated and not committed. Run these from `apple/`.

```sh
xcodegen generate

# macOS
xcodebuild -project Vortex.xcodeproj -scheme Vortex_macOS -destination 'platform=macOS' build
xcodebuild -project Vortex.xcodeproj -scheme Vortex_macOS -destination 'platform=macOS' test

# iOS simulator (pick any installed one from `xcrun simctl list devices available`)
xcodebuild -project Vortex.xcodeproj -scheme Vortex_iOS -destination 'platform=iOS Simulator,name=iPhone 17' build
xcodebuild -project Vortex.xcodeproj -scheme Vortex_iOS -destination 'platform=iOS Simulator,name=iPhone 17' test
```

Code lives in the `VortexKit` package (`Screens`, `Core`, `Playback`); `App/` is only the entry point.

## Signing

Simulator and local Mac builds need no team. To run on a device, create `apple/Signing.local.xcconfig` (gitignored) with:

```
DEVELOPMENT_TEAM = YOURTEAMID
```

Don't pick the team in Xcode's UI: that writes it into the generated project, and the next `xcodegen generate` drops it.
