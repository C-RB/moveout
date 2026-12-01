package com.moveout.app.pose

import android.util.Log

/** Resume en el registro lo que ve MediaPipe (solo números, nunca imágenes). */
class PoseDiagnostics {
    private var frames = 0
    private var framesWithPerson = 0
    private var inferenceMs = 0L
    private var lastReportMs = 0L

    fun record(landmarks: List<PoseLandmark>, elapsedMs: Long, nowMs: Long, imageSize: String) {
        frames++
        inferenceMs += elapsedMs
        if (landmarks.isNotEmpty()) framesWithPerson++
        if (nowMs - lastReportMs < REPORT_EVERY_MS) return

        Log.i(
            TAG,
            "cuadros=$frames conPersona=$framesWithPerson inferencia=${inferenceMs / frames}ms " +
                "imagen=$imageSize ${visibilitySummary(landmarks)}",
        )
        frames = 0
        framesWithPerson = 0
        inferenceMs = 0
        lastReportMs = nowMs
    }

    private fun visibilitySummary(landmarks: List<PoseLandmark>): String {
        if (landmarks.isEmpty()) return "sin puntos"
        return KEY_POINTS.entries.joinToString(" ") { (name, indices) ->
            val best = indices.maxOf { landmarks[it].visibility }
            "$name=${"%.2f".format(best)}"
        }
    }

    private companion object {
        const val TAG = "PoseModule"
        const val REPORT_EVERY_MS = 2_000L
        val KEY_POINTS = mapOf(
            "hombro" to listOf(11, 12),
            "cadera" to listOf(23, 24),
            "rodilla" to listOf(25, 26),
            "tobillo" to listOf(27, 28),
        )
    }
}
