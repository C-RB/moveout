package com.moveout.app.module

import android.content.Context
import com.lynx.jsbridge.LynxMethod
import com.lynx.jsbridge.LynxModule

/** Puente con JavaScript (`NativeModules.NavigationModule`). */
class NavigationModule(context: Context, extraData: Any?) : LynxModule(context, extraData) {

    private val host = extraData as NavigationHost

    @LynxMethod
    fun setCanGoBack(canGoBack: Boolean) {
        host.setCanGoBack(canGoBack)
    }
}
