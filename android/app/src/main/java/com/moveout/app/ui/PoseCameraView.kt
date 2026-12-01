package com.moveout.app.ui

import android.content.Context
import android.widget.FrameLayout
import androidx.camera.view.PreviewView

/** Vista previa de la cámara con el esqueleto superpuesto. */
class PoseCameraView(context: Context) : FrameLayout(context) {

    val preview = PreviewView(context).apply {
        implementationMode = PreviewView.ImplementationMode.COMPATIBLE
        scaleType = PreviewView.ScaleType.FILL_CENTER
    }
    val skeleton = SkeletonOverlayView(context)

    init {
        addView(preview)
        addView(skeleton)
    }

    // Lynx posiciona esta vista sin medir a los hijos: hay que hacerlo aquí.
    override fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {
        val width = right - left
        val height = bottom - top
        for (child in listOf(preview, skeleton)) {
            child.measure(
                MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY),
            )
            child.layout(0, 0, width, height)
        }
    }
}
