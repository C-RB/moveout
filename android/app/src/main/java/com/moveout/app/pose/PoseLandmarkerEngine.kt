package com.moveout.app.pose

import android.content.Context
import android.graphics.Bitmap
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarker
import java.io.Closeable

/** Un punto del cuerpo; x e y normalizados entre 0 y 1. */
data class PoseLandmark(val x: Float, val y: Float, val z: Float, val visibility: Float)

/**
 * Envuelve MediaPipe Pose Landmarker. Todo corre en el teléfono: no hay red ni video guardado.
 */
class PoseLandmarkerEngine(context: Context) : Closeable {

    private val landmarker: PoseLandmarker = createLandmarker(context)

    // MediaPipe exige marcas de tiempo estrictamente crecientes.
    private var lastTimestampMs = -1L

    /** Devuelve los 33 puntos de la persona, o una lista vacía si no hay nadie en cuadro. */
    fun detect(bitmap: Bitmap, timestampMs: Long): List<PoseLandmark> {
        val safeTimestamp = maxOf(timestampMs, lastTimestampMs + 1)
        lastTimestampMs = safeTimestamp

        val result = landmarker.detectForVideo(BitmapImageBuilder(bitmap).build(), safeTimestamp)
        val landmarks = result.landmarks().firstOrNull() ?: return emptyList()
        return landmarks.map { point ->
            PoseLandmark(point.x(), point.y(), point.z(), point.visibility().orElse(0f))
        }
    }

    override fun close() = landmarker.close()

    private companion object {
        const val MODEL_ASSET = "pose_landmarker_full.task"
        const val MIN_CONFIDENCE = 0.5f

        fun createLandmarker(context: Context): PoseLandmarker {
            val options = PoseLandmarker.PoseLandmarkerOptions.builder()
                .setBaseOptions(BaseOptions.builder().setModelAssetPath(MODEL_ASSET).build())
                .setRunningMode(RunningMode.VIDEO)
                .setNumPoses(1)
                .setMinPoseDetectionConfidence(MIN_CONFIDENCE)
                .setMinPosePresenceConfidence(MIN_CONFIDENCE)
                .setMinTrackingConfidence(MIN_CONFIDENCE)
                .build()
            return PoseLandmarker.createFromOptions(context, options)
        }
    }
}
