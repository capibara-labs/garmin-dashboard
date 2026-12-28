package com.ahilallevas.app

import android.content.Context
import java.util.UUID

/** A random value made once per install and kept encrypted: it ties a sign-in code to the phone that asked for it. It survives signing out. */
object PhoneMark {
    fun of(context: Context): String {
        val store = AlmacenSesion(context.applicationContext, "phone_mark", "valor", "ahi_marca")
        return store.leer() ?: UUID.randomUUID().toString().also { store.guardar(it) }
    }
}
