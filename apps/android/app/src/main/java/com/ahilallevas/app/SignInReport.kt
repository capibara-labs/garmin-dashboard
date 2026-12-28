package com.ahilallevas.app

// Sign-in failures: no attempt ends silently, and each one is reported to `POST /api/app/fallo`.
// Pure logic only (no Android classes). Exception messages, e-mails, tokens and nonces are never kept or sent.

/** Outcome of asking the system for the Google account. */
sealed class GoogleResultado {
    data class Token(val idToken: String) : GoogleResultado()
    /** Credential Manager also reports real failures as a cancellation, so it is never silent. */
    data class Cancelado(val code: Int? = null) : GoogleResultado() {
        /** The server rates a first cancellation lower than any other failure. */
        val cause: String get() = SignInReport.CANCELLED
    }
    /** [cause] is a hard-coded exception name: R8 renames classes in release builds. */
    data class Falla(val cause: String, val code: Int? = null) : GoogleResultado()
}

enum class SignInMethod(val wire: String) { GOOGLE("google"), EMAIL("correo") }

enum class SignInStep(val wire: String) { NONCE("nonce"), PROVIDER("proveedor"), SERVER("servidor") }

data class SignInReport(
    val method: SignInMethod,
    val step: SignInStep,
    val cause: String,
    val code: Int?,
    val attempt: Int,
    val app: String?,
) {
    fun fields(): Map<String, Any> = buildMap {
        put("plataforma", "android")
        put("metodo", method.wire)
        put("paso", step.wire)
        put("causa", cause)
        code?.takeIf { it in 0..99_999 }?.let { put("codigo", it) }
        put("intento", attempt.coerceIn(1, 20))
        app?.takeIf { VERSION.matches(it) }?.let { put("app", it) }
    }

    companion object {
        const val CANCELLED = "cancelled"
        private val VERSION = Regex("""\d{1,3}(\.\d{1,3}){1,2}""")
        private val BRACKET_CODE = Regex("""^\[(\d{1,5})]""")

        /** The number at the start of a Credential Manager message (`[16] ...`); only the number is ever taken. */
        fun codeOf(message: CharSequence?): Int? =
            message?.let { BRACKET_CODE.find(it) }?.groupValues?.get(1)?.toInt()

        /** Cause word of a server call that did not work; null when it did. */
        fun causeOf(result: Resultado<*>): String? = when (result) {
            is Resultado.Ok -> null
            Resultado.Invalido -> "invalid"
            Resultado.Limite -> "limit"
            Resultado.Red -> "offline"
            Resultado.Tiempo -> "timeout"
            Resultado.Servidor -> "server"
        }

        /** E-mail code flow: only timeouts and server failures are reported (not a wrong code or address). */
        fun emailCauseOf(result: Resultado<*>): String? =
            if (result == Resultado.Tiempo || result == Resultado.Servidor) causeOf(result) else null
    }
}

/** Failures or cancellations in a row, per method, since the screen opened. */
class SignInAttempts {
    private val counts = mutableMapOf<SignInMethod, Int>()

    fun fail(method: SignInMethod): Int = ((counts[method] ?: 0) + 1).coerceAtMost(20).also { counts[method] = it }

    fun succeed(method: SignInMethod) {
        counts.remove(method)
    }
}

/** What the entry screen shows. */
internal enum class Falla { RED, TIEMPO, SERVIDOR, CODIGO, LIMITE, CORREO, GOOGLE, GOOGLE_CANCELADO }

/** Message for a Google attempt that ended without a token. */
internal fun fallaDeProveedor(result: GoogleResultado): Falla? = when (result) {
    is GoogleResultado.Token -> null
    is GoogleResultado.Cancelado -> Falla.GOOGLE_CANCELADO
    is GoogleResultado.Falla -> Falla.GOOGLE
}
