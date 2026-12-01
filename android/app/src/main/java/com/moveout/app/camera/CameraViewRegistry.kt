package com.moveout.app.camera

import com.moveout.app.ui.PoseCameraView

// La vista de la cámara puede crearse antes o después de iniciar la detección.
object CameraViewRegistry {
    @Volatile
    var view: PoseCameraView? = null
        private set

    var onViewChanged: (() -> Unit)? = null

    fun attach(newView: PoseCameraView) {
        view = newView
        onViewChanged?.invoke()
    }

    fun detach(oldView: PoseCameraView) {
        if (view === oldView) view = null
    }
}
