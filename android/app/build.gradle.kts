plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.moveout.app"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.moveout.app"
        minSdk = 29
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }

    // El modelo de MediaPipe pesa ~9 MB: no se versiona (ver scripts/fetch-pose-model.sh).
    androidResources { noCompress += "task" }
}

val lynxVersion = "4.2.0"
val cameraXVersion = "1.4.2"

dependencies {
    // Lynx
    implementation("org.lynxsdk.lynx:lynx:$lynxVersion")
    implementation("org.lynxsdk.lynx:lynx-jssdk:$lynxVersion")
    implementation("org.lynxsdk.lynx:lynx-trace:$lynxVersion")
    implementation("org.lynxsdk.lynx:primjs:4.2.1")
    implementation("org.lynxsdk.lynx:lynx-service-image:$lynxVersion")
    implementation("org.lynxsdk.lynx:lynx-service-http:$lynxVersion")
    implementation("org.lynxsdk.lynx:lynx-service-log:$lynxVersion")
    implementation("org.lynxsdk.lynx:service-api:$lynxVersion")
    // Fresco 2.x: la 3.x cierra la app al dibujar una imagen (CloseableBitmap pasó a ser interfaz).
    implementation("com.facebook.fresco:fresco:2.3.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")

    // Cámara y MediaPipe
    implementation("androidx.camera:camera-core:$cameraXVersion")
    implementation("androidx.camera:camera-camera2:$cameraXVersion")
    implementation("androidx.camera:camera-lifecycle:$cameraXVersion")
    implementation("androidx.camera:camera-view:$cameraXVersion")
    implementation("com.google.mediapipe:tasks-vision:0.10.14")

    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.activity:activity-ktx:1.9.3")
}
