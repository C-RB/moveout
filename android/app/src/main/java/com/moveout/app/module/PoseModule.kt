package com.moveout.app.module

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.lynx.jsbridge.LynxMethod
import com.lynx.jsbridge.LynxModule
import com.moveout.app.pose.PoseEventEmitter
import com.moveout.app.pose.PoseSession
import com.moveout.app.pose.PoseStatus

/** Puente con JavaScript (`NativeModules.PoseModule`): atiende las llamadas y el permiso de cámara. */
class PoseModule(context: Context, extraData: Any?) : LynxModule(context, extraData) {

    private val host = extraData as PoseHost
    private val mainHandler = Handler(Looper.getMainLooper())
    private val events = PoseEventEmitter(host::emit)
    private val session = PoseSession(context, host.lifecycleOwner, events)

    // Evita abrir la cámara si se salió de la pantalla mientras se pedía el permiso.
    private var isRequested = false

    @LynxMethod
    fun start() {
        mainHandler.post {
            isRequested = true
            if (host.hasCameraPermission()) openIfRequested()
            else host.requestCameraPermission { granted ->
                if (granted) openIfRequested() else events.status(PoseStatus.CAMERA_UNAVAILABLE)
            }
        }
    }

    @LynxMethod
    fun stop() {
        mainHandler.post { close() }
    }

    override fun destroy() {
        mainHandler.post { close() }
        super.destroy()
    }

    private fun openIfRequested() {
        if (isRequested) session.open()
    }

    private fun close() {
        isRequested = false
        session.close()
    }
}
