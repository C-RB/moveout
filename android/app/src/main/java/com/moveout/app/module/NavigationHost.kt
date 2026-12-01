package com.moveout.app.module

/** Lo que el módulo de navegación necesita de la Activity. */
interface NavigationHost {
    /** Si es falso, el botón "atrás" de Android sale de la aplicación. */
    fun setCanGoBack(canGoBack: Boolean)
}
