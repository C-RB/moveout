package com.moveout.app.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.view.View
import com.moveout.app.pose.PoseLandmark

/** Dibuja el esqueleto detectado encima de la vista previa de la cámara frontal. */
class SkeletonOverlayView(context: Context) : View(context) {

    private data class Pose(val landmarks: List<PoseLandmark>, val imageWidth: Int, val imageHeight: Int)

    @Volatile
    private var pose: Pose? = null

    private val density = resources.displayMetrics.density

    private val bonePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#999BFF")
        strokeWidth = 4 * density
        strokeCap = Paint.Cap.ROUND
    }
    private val jointPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }

    /** Se puede llamar desde cualquier hilo. */
    fun show(landmarks: List<PoseLandmark>, imageWidth: Int, imageHeight: Int) {
        pose = Pose(landmarks, imageWidth, imageHeight)
        postInvalidate()
    }

    fun clear() {
        pose = null
        postInvalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val current = pose ?: return
        // Mismo recorte que la vista previa (FILL_CENTER) para que los puntos caigan sobre el cuerpo.
        val scale = maxOf(width.toFloat() / current.imageWidth, height.toFloat() / current.imageHeight)
        val offsetX = (width - current.imageWidth * scale) / 2
        val offsetY = (height - current.imageHeight * scale) / 2

        // La cámara frontal se muestra como espejo, así que x se invierte.
        fun screenX(point: PoseLandmark) = (1 - point.x) * current.imageWidth * scale + offsetX
        fun screenY(point: PoseLandmark) = point.y * current.imageHeight * scale + offsetY

        fun visiblePoint(index: Int): PoseLandmark? =
            current.landmarks.getOrNull(index)?.takeIf { it.visibility >= MIN_VISIBILITY }

        for ((from, to) in BONES) {
            val start = visiblePoint(from) ?: continue
            val end = visiblePoint(to) ?: continue
            canvas.drawLine(screenX(start), screenY(start), screenX(end), screenY(end), bonePaint)
        }
        for (index in JOINTS) {
            val point = visiblePoint(index) ?: continue
            canvas.drawCircle(screenX(point), screenY(point), 5 * density, jointPaint)
        }
    }

    private companion object {
        const val MIN_VISIBILITY = 0.5f

        // Índices de MediaPipe Pose: hombros, brazos, tronco y piernas.
        val BONES = listOf(
            11 to 12,
            11 to 13, 13 to 15,
            12 to 14, 14 to 16,
            11 to 23, 12 to 24, 23 to 24,
            23 to 25, 25 to 27,
            24 to 26, 26 to 28,
        )
        val JOINTS = listOf(0) + BONES.flatMap { listOf(it.first, it.second) }.distinct()
    }
}
