plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "com.veilbreaker.companion"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.veilbreaker.companion"
        minSdk = 29
        targetSdk = 35
        versionCode = 49
        versionName = "0.8.40-dev"
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { buildConfig = true }
    sourceSets["main"].assets.srcDir("../../src/veilbreaker/assets/cellular")
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all { test ->
                test.maxHeapSize = "2g"
                System.getenv("ROBOLECTRIC_REPO_URL")?.let { url -> test.systemProperty("robolectric.dependency.repo.url", url) }
            }
        }
    }
}
dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    testImplementation("org.robolectric:robolectric:4.18")
}
