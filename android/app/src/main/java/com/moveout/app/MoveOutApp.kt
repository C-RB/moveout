package com.moveout.app

import android.app.Application
import com.lynx.service.http.LynxHttpService
import com.lynx.service.image.LynxImageService
import com.lynx.service.log.LynxLogService
import com.lynx.tasm.LynxEnv
import com.lynx.tasm.service.LynxServiceCenter
import com.facebook.drawee.backends.pipeline.Fresco
import com.moveout.app.lynx.AppFonts

class MoveOutApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Fresco.initialize(this)
        registerLynxServices()
        LynxEnv.inst().init(this, null, null, null)
        AppFonts.register(this)
    }

    private fun registerLynxServices() {
        with(LynxServiceCenter.inst()) {
            registerService(LynxImageService.getInstance())
            registerService(LynxLogService)
            registerService(LynxHttpService)
        }
    }
}
