package com.moveout.app.module

interface NavigationHost {
    // Con false, el botón atrás sale de la app.
    fun setCanGoBack(canGoBack: Boolean)
}
