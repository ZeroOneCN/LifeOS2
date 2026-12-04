plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    // 包名与目录保持一致：com.lifeos.mobile（与后端 LifeOS 命名空间对齐）
    namespace = "com.lifeos.mobile"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "com.lifeos.mobile"
        // P1 决策：minSdk 固定 26（Android 8.0），见 docs/移动端可行性研究/P1_工程骨架.md
        minSdk = 26
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
            // 发布包只保留 ARM。Flutter 的 --target-platform 管不到依赖里预编译 AAR
            // 自带的 x86/x86_64 .so（如 libdartjni.so），这里在打包阶段剔除；
            // 只限定 release，避免影响 x86_64 模拟器上的 debug 运行。
            packaging {
                jniLibs {
                    excludes += setOf("lib/x86/**", "lib/x86_64/**")
                }
            }
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
