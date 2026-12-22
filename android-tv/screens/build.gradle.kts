plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.compose.compiler)
}

android {
    namespace = "io.github.mfan88.vortex.screens"
    compileSdk { version = release(37) { minorApiLevel = 1 } }
    defaultConfig { minSdk = 24 }
    buildFeatures { compose = true }
}

dependencies {
    implementation(project(":core"))
    implementation(project(":playback"))
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.tv.material)
    testImplementation(libs.junit)
}
