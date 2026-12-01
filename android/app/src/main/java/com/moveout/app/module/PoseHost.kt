package com.moveout.app.module

import androidx.lifecycle.LifecycleOwner

interface PoseHost {
    val lifecycleOwner: LifecycleOwner
    fun hasCameraPermission(): Boolean
    fun requestCameraPermission(onResult: (granted: Boolean) -> Unit)

    fun emit(eventName: String, payloadJson: String)
}
