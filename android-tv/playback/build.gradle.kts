plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "io.github.mfan88.vortex.playback"
    compileSdk { version = release(37) { minorApiLevel = 1 } }
    defaultConfig { minSdk = 24 }
}

dependencies {
    testImplementation(libs.junit)
}
