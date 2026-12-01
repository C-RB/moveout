package com.moveout.app.lynx

import android.content.Context
import android.graphics.Typeface
import com.lynx.tasm.behavior.shadow.text.TypefaceCache
import com.moveout.app.R

// Los nombres de familia coinciden con theme/typography.ts.
object AppFonts {

    fun register(context: Context) {
        cache(context, "Inter", Typeface.NORMAL, R.font.inter_regular)
        cache(context, "Inter", Typeface.BOLD, R.font.inter_bold)
        // Lynx solo distingue normal y negrita: el peso medio va como familia aparte.
        cache(context, "Inter Medium", Typeface.NORMAL, R.font.inter_medium)
    }

    private fun cache(context: Context, family: String, style: Int, font: Int) {
        TypefaceCache.cacheTypeface(family, style, context.resources.getFont(font))
    }
}
