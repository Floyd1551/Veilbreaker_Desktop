plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
// Robolectric's Android runtime is resolved by Gradle so tests run offline instead of downloading it.
val robolectricRuntime: Configuration by configurations.creating { isTransitive = false }
val robolectricJars = layout.buildDirectory.dir("robolectric-jars")
val copyRobolectricJars by tasks.registering(Sync::class) { from(robolectricRuntime); into(robolectricJars) }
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
                test.dependsOn(copyRobolectricJars)
                test.systemProperty("robolectric.offline", "true")
                test.systemProperty("robolectric.dependency.dir", robolectricJars.get().asFile.absolutePath)
            }
        }
    }
}
dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    testImplementation("org.robolectric:robolectric:4.18")
    robolectricRuntime("org.robolectric:android-all-instrumented:15-robolectric-14663667-2-i7")
}
