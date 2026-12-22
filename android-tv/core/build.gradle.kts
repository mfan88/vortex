plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "io.github.mfan88.vortex.core"
    compileSdk { version = release(37) { minorApiLevel = 1 } }
    defaultConfig { minSdk = 24 }
    // The Jellyfin SDK uses java.time, which API 24 and 25 lack.
    compileOptions { isCoreLibraryDesugaringEnabled = true }
}

dependencies {
    coreLibraryDesugaring(libs.desugar.jdk.libs)
    implementation(libs.jellyfin.core)
    testImplementation(libs.junit)
}
