plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "io.github.mfan88.vortex.playback"
    compileSdk = 37
    defaultConfig { minSdk = 24 }
}

dependencies {
    testImplementation(libs.junit)
}
