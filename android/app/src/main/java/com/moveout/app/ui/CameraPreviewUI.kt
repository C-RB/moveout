package com.moveout.app.ui

import android.content.Context
import com.lynx.tasm.behavior.Behavior
import com.lynx.tasm.behavior.LynxContext
import com.lynx.tasm.behavior.ui.LynxUI
import com.moveout.app.camera.CameraViewRegistry

/** Elemento `<camera-preview />` de Lynx: cámara frontal y esqueleto. El video no sale del teléfono. */
class CameraPreviewUI(context: LynxContext) : LynxUI<PoseCameraView>(context) {

    override fun createView(context: Context): PoseCameraView =
        PoseCameraView(context).also { CameraViewRegistry.attach(it) }

    override fun onDetach() {
        super.onDetach()
        CameraViewRegistry.detach(view)
    }

    companion object {
        const val TAG_NAME = "camera-preview"

        val behavior: Behavior = object : Behavior(TAG_NAME) {
            override fun createUI(context: LynxContext) = CameraPreviewUI(context)
        }
    }
}
