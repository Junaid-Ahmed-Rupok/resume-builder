import java.net.URI

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// The website the app opens. Set it when building:
//   ./gradlew assembleRelease -PseamlineUrl=https://your-domain.com
// or with the SEAMLINE_SITE_URL environment variable (the GitHub workflow does this).
val siteUrl: String = ((findProperty("seamlineUrl") as String?) ?: System.getenv("SEAMLINE_SITE_URL") ?: "")
    .trim().trimEnd('/')
if (siteUrl.isNotEmpty()) {
    val uri = URI(siteUrl)
    require(uri.scheme == "https" && !uri.host.isNullOrBlank()) {
        "The site address must start with https:// (got \"$siteUrl\")."
    }
}

// The offline resume builder (../offline/builder, shared with the Windows app) goes into the
// APK as assets/builder/. The app opens it when no website address is set.
val offlineAssets = layout.buildDirectory.dir("generated/offlineAssets")
val copyOfflineBuilder = tasks.register<Copy>("copyOfflineBuilder") {
    from(rootProject.file("../offline/builder")) { into("builder") }
    into(offlineAssets)
}

// Each GitHub build gets a higher version number, so a new APK installs over the old one.
val buildNumber: Int = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()

android {
    namespace = "com.seamline.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.seamline.app"
        minSdk = 24
        targetSdk = 35
        versionCode = buildNumber
        versionName = "1.1.$buildNumber"
        buildConfigField("String", "SITE_URL", "\"$siteUrl\"")
    }

    signingConfigs {
        create("release") {
            // Your own private key, from GitHub secrets (see android/README.md), when it's set.
            // Otherwise the shared test key in app/signing/, which is fine for trying the app and
            // passing it to friends, but not for Google Play.
            val ownKey = System.getenv("SEAMLINE_KEYSTORE_FILE")
            if (!ownKey.isNullOrBlank()) {
                storeFile = file(ownKey)
                storePassword = System.getenv("SEAMLINE_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("SEAMLINE_KEY_ALIAS")
                keyPassword = System.getenv("SEAMLINE_KEY_PASSWORD")
            } else {
                storeFile = file("signing/seamline-shared-test.jks")
                storePassword = "seamline-test"
                keyAlias = "seamline-test"
                keyPassword = "seamline-test"
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = signingConfigs.getByName("release")
        }
        debug {
            applicationIdSuffix = ".debug"
        }
    }

    buildFeatures {
        buildConfig = true
    }

    sourceSets["main"].assets.srcDir(copyOfflineBuilder)

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

tasks.named("preBuild") { dependsOn(copyOfflineBuilder) }

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.core:core-splashscreen:1.0.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
    implementation("androidx.webkit:webkit:1.12.1")
    implementation("androidx.swiperefreshlayout:swiperefreshlayout:1.1.0")
    implementation("com.google.android.material:material:1.12.0")
}
