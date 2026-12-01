package com.moveout.app.module

import androidx.lifecycle.LifecycleOwner

/** Lo que el módulo necesita de la Activity que aloja la vista de Lynx. */
interface PoseHost {
    val lifecycleOwner: LifecycleOwner
    fun hasCameraPermission(): Boolean
    fun requestCameraPermission(onResult: (granted: Boolean) -> Unit)

    /** Envía un evento global a JavaScript. */
    fun emit(eventName: String, payloadJson: String)
}
