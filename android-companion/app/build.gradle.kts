import java.util.Properties

plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
// Release signing reads a properties file kept outside the repository, beside the key:
// the file named by VEILBREAKER_SIGNING_PROPERTIES, else ~/.veilbreaker-signing/signing.properties.
// It holds storeFile, storePassword, keyAlias and keyPassword. With no file, release builds are unsigned.
val signingPropertiesFile = (System.getenv("VEILBREAKER_SIGNING_PROPERTIES")?.takeIf { it.isNotBlank() }?.let(::File)
    ?: File(System.getProperty("user.home"), ".veilbreaker-signing/signing.properties"))
val signingProperties: Properties? = signingPropertiesFile.takeIf { it.isFile }?.let { file ->
    Properties().apply { file.inputStream().use(::load) }.also { properties ->
        val missing = listOf("storeFile", "storePassword", "keyAlias", "keyPassword").filter { properties.getProperty(it).isNullOrBlank() }
        if (missing.isNotEmpty()) throw GradleException("Release signing properties are incomplete: missing ${missing.joinToString(", ")}")
    }
}
// Robolectric's Android runtimes are resolved by Gradle so tests run offline instead of downloading them.
// One per SDK the tests use; each version must match the Robolectric version in dependencies below.
// Resolved separately because Gradle would otherwise keep only the newest version of the module.
val robolectricRuntimes = listOf(
    "org.robolectric:android-all-instrumented:15-robolectric-14663667-2-i7",
    "org.robolectric:android-all-instrumented:13-robolectric-9030017-i7",
)
val robolectricJars = layout.buildDirectory.dir("robolectric-jars")
val copyRobolectricJars by tasks.registering(Sync::class) {
    robolectricRuntimes.forEach { from(configurations.detachedConfiguration(dependencies.create(it)).apply { isTransitive = false }) }
    into(robolectricJars)
}
android {
    namespace = "com.veilbreaker.companion"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.veilbreaker.companion"
        minSdk = 29
        targetSdk = 35
        versionCode = 100
        versionName = "1.0.0"
    }
    signingProperties?.let { properties ->
        signingConfigs.create("release") {
            // A relative storeFile is read beside the properties file.
            storeFile = signingPropertiesFile.parentFile.resolve(properties.getProperty("storeFile"))
            storePassword = properties.getProperty("storePassword")
            keyAlias = properties.getProperty("keyAlias")
            keyPassword = properties.getProperty("keyPassword")
        }
    }
    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            if (signingProperties != null) signingConfig = signingConfigs.getByName("release")
        }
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
}
