# Vortex for Android TV

Kotlin and Compose for TV, Android 7.0 (API 24) and up, 32-bit and 64-bit.

Modules: `app` (launcher activity), `screens` (UI), `core` (Jellyfin), `playback` (empty until Media3 arrives).

You need JDK 21 and an Android SDK. Set `ANDROID_HOME`, or put `sdk.dir=/path/to/sdk` in `local.properties`. Gradle fetches SDK platform 37.1 if you have accepted the SDK licences.

Run from this folder:

```sh
./gradlew assembleDebug                                  # build
./gradlew testDebugUnitTest lintDebug                    # test and lint
adb connect <box-ip>                                     # box with network debugging on
./gradlew installDebug                                   # install
adb shell am start -n io.github.mfan88.vortex/.MainActivity
```
