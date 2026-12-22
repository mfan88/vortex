// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "VortexKit",
    platforms: [.iOS("17.4"), .macOS("14.4")],
    products: [
        .library(name: "Screens", targets: ["Screens"]),
        .library(name: "Core", targets: ["Core"]),
        .library(name: "Playback", targets: ["Playback"]),
    ],
    dependencies: [
        .package(url: "https://github.com/jellyfin/jellyfin-sdk-swift", exact: "3.4.0"),
    ],
    targets: [
        .target(name: "Screens", dependencies: ["Core", "Playback"]),
        .target(name: "Core", dependencies: [.product(name: "JellyfinAPI", package: "jellyfin-sdk-swift")]),
        .target(name: "Playback"),
        .testTarget(name: "ScreensTests", dependencies: ["Screens"]),
        .testTarget(name: "CoreTests", dependencies: ["Core"]),
        .testTarget(name: "PlaybackTests", dependencies: ["Playback"]),
    ]
)
