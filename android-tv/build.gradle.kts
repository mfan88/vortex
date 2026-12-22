plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    // Also sets the Kotlin version used by AGP's built-in Kotlin.
    alias(libs.plugins.compose.compiler) apply false
}
