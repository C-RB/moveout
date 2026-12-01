package com.moveout.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import com.lynx.react.bridge.JavaOnlyArray
import com.lynx.tasm.LynxView
import com.lynx.tasm.LynxViewBuilder
import com.moveout.app.lynx.AssetTemplateProvider
import com.moveout.app.module.NavigationHost
import com.moveout.app.module.NavigationModule
import com.moveout.app.module.PoseHost
import com.moveout.app.module.PoseModule
import com.moveout.app.ui.CameraPreviewUI

/** Aloja la interfaz de Lynx y le presta al módulo de pose la cámara y los permisos. */
class MainActivity : AppCompatActivity(), PoseHost, NavigationHost {

    private lateinit var lynxView: LynxView
    private var permissionCallback: ((Boolean) -> Unit)? = null

    // Activo solo cuando la interfaz tiene una pantalla anterior.
    private val backCallback = object : OnBackPressedCallback(false) {
        override fun handleOnBackPressed() {
            lynxView.sendGlobalEvent(BACK_EVENT, JavaOnlyArray())
        }
    }

    private val permissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            permissionCallback?.invoke(granted)
            permissionCallback = null
        }

    override val lifecycleOwner: LifecycleOwner get() = this

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lynxView = buildLynxView()
        setContentView(lynxView)
        onBackPressedDispatcher.addCallback(this, backCallback)
        lynxView.renderTemplateUrl(BUNDLE_NAME, "")
    }

    private fun buildLynxView(): LynxView {
        val builder = LynxViewBuilder().apply {
            setTemplateProvider(AssetTemplateProvider(this@MainActivity))
            addBehavior(CameraPreviewUI.behavior)
            registerModule(POSE_MODULE_NAME, PoseModule::class.java, this@MainActivity)
            registerModule(NAVIGATION_MODULE_NAME, NavigationModule::class.java, this@MainActivity)
        }
        return builder.build(this)
    }

    override fun hasCameraPermission(): Boolean =
        ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) ==
            PackageManager.PERMISSION_GRANTED

    override fun requestCameraPermission(onResult: (Boolean) -> Unit) {
        permissionCallback = onResult
        permissionLauncher.launch(Manifest.permission.CAMERA)
    }

    override fun emit(eventName: String, payloadJson: String) {
        runOnUiThread { lynxView.sendGlobalEvent(eventName, JavaOnlyArray().apply { pushString(payloadJson) }) }
    }

    override fun setCanGoBack(canGoBack: Boolean) {
        runOnUiThread { backCallback.isEnabled = canGoBack }
    }

    override fun onDestroy() {
        lynxView.destroy()
        super.onDestroy()
    }

    private companion object {
        const val BUNDLE_NAME = "main.lynx.bundle"
        const val POSE_MODULE_NAME = "PoseModule"
        const val NAVIGATION_MODULE_NAME = "NavigationModule"
        const val BACK_EVENT = "moveout:back"
    }
}
