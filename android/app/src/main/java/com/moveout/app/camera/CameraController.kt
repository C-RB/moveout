package com.moveout.app.camera

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Matrix
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.UseCase
import androidx.camera.view.PreviewView
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

/** Cuadro ya girado en vertical, listo para MediaPipe. */
typealias FrameListener = (bitmap: Bitmap, timestampMs: Long) -> Unit

/** Abre la cámara frontal con CameraX: vista previa (si existe) y análisis de cuadros. */
class CameraController(
    private val context: Context,
    private val previewView: () -> PreviewView?,
    private val onFrame: FrameListener,
) {

    private val analysisExecutor: ExecutorService = Executors.newSingleThreadExecutor()
    private var provider: ProcessCameraProvider? = null

    /** Debe llamarse en el hilo principal. */
    fun start(owner: LifecycleOwner, onError: (Throwable) -> Unit) {
        val future = ProcessCameraProvider.getInstance(context)
        future.addListener({
            try {
                provider = future.get().also { bind(it, owner) }
            } catch (error: Exception) {
                onError(error)
            }
        }, ContextCompat.getMainExecutor(context))
    }

    /** Vuelve a enlazar para incluir una vista previa creada después de iniciar. */
    fun rebind(owner: LifecycleOwner) {
        provider?.let { bind(it, owner) }
    }

    fun stop() {
        provider?.unbindAll()
        provider = null
    }

    /**
     * Cierra la cámara. `onIdle` corre en el hilo de análisis después del último cuadro,
     * para liberar ahí lo que el análisis estaba usando.
     */
    fun release(onIdle: () -> Unit) {
        stop()
        analysisExecutor.execute(onIdle)
        analysisExecutor.shutdown()
    }

    private fun bind(provider: ProcessCameraProvider, owner: LifecycleOwner) {
        val useCases = mutableListOf<UseCase>(buildAnalysis())
        previewView()?.let { view ->
            useCases += Preview.Builder().build().also { it.surfaceProvider = view.surfaceProvider }
        }
        provider.unbindAll()
        provider.bindToLifecycle(owner, CameraSelector.DEFAULT_FRONT_CAMERA, *useCases.toTypedArray())
    }

    private fun buildAnalysis(): ImageAnalysis =
        ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()
            .also { it.setAnalyzer(analysisExecutor, ::analyze) }

    private fun analyze(image: ImageProxy) {
        image.use {
            val upright = it.toBitmap().rotated(it.imageInfo.rotationDegrees)
            onFrame(upright, it.imageInfo.timestamp / NANOS_PER_MILLI)
        }
    }

    private fun Bitmap.rotated(degrees: Int): Bitmap {
        if (degrees == 0) return this
        val matrix = Matrix().apply { postRotate(degrees.toFloat()) }
        return Bitmap.createBitmap(this, 0, 0, width, height, matrix, true)
    }

    private companion object {
        const val NANOS_PER_MILLI = 1_000_000L
    }
}
