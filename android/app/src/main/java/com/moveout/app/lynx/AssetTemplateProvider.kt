package com.moveout.app.lynx

import android.content.Context
import com.lynx.tasm.provider.AbsTemplateProvider

/** Carga los bundles de Lynx desde `assets/` (el resultado de `npx rspeedy build`). */
class AssetTemplateProvider(private val context: Context) : AbsTemplateProvider() {
    override fun loadTemplate(uri: String, callback: Callback) {
        try {
            context.assets.open(uri).use { callback.onSuccess(it.readBytes()) }
        } catch (error: Exception) {
            callback.onFailed(error.message ?: "No se pudo leer $uri")
        }
    }
}
