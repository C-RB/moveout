package com.moveout.app.pose

import android.content.Context
import android.graphics.Bitmap
import android.os.SystemClock
import android.util.Log
import androidx.lifecycle.LifecycleOwner
import com.moveout.app.camera.CameraController
import com.moveout.app.camera.CameraViewRegistry

/** Ciclo de vida de una detección: cámara + MediaPipe + dibujo + aviso a JavaScript. */
class PoseSession(
    private val context: Context,
    private val lifecycleOwner: LifecycleOwner,
    private val events: PoseEventEmitter,
) {
    private var engine: PoseLandmarkerEngine? = null
    private var camera: CameraController? = null
    private val diagnostics = PoseDiagnostics()

    fun open() {
        if (camera != null) return
        events.status(PoseStatus.DETECTING)
        try {
            val newEngine = PoseLandmarkerEngine(context).also { engine = it }
            val newCamera = CameraController(context, { CameraViewRegistry.view?.preview }) { bitmap, timestampMs ->
                analyze(newEngine, bitmap, timestampMs)
            }
            camera = newCamera
            newCamera.start(lifecycleOwner, ::reportFailure)
            CameraViewRegistry.onViewChanged = { newCamera.rebind(lifecycleOwner) }
        } catch (error: Throwable) {
            // Throwable: una librería nativa ausente es un Error, no una Exception.
            close()
            reportFailure(error)
        }
    }

    fun close() {
        CameraViewRegistry.onViewChanged = null
        CameraViewRegistry.view?.skeleton?.clear()
        val closingEngine = engine
        camera?.release { closingEngine?.close() } ?: closingEngine?.close()
        camera = null
        engine = null
        events.reset()
    }

    /** Corre en el hilo de análisis. */
    private fun analyze(detector: PoseLandmarkerEngine, bitmap: Bitmap, timestampMs: Long) {
        val startedMs = SystemClock.uptimeMillis()
        val landmarks = detector.detect(bitmap, timestampMs)
        val nowMs = SystemClock.uptimeMillis()

        CameraViewRegistry.view?.skeleton?.show(landmarks, bitmap.width, bitmap.height)
        diagnostics.record(landmarks, nowMs - startedMs, nowMs, "${bitmap.width}x${bitmap.height}")
        events.status(if (landmarks.isEmpty()) PoseStatus.NO_PERSON else PoseStatus.PERSON_FOUND)
        events.frame(landmarks, nowMs)
    }

    private fun reportFailure(error: Throwable) {
        Log.e(LOG_TAG, "No se pudo iniciar la cámara o MediaPipe", error)
        events.status(PoseStatus.CAMERA_UNAVAILABLE)
    }

    private companion object {
        const val LOG_TAG = "PoseModule"
    }
}
