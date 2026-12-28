package com.ahilallevas.app.sources

/**
 * Tells the open page to quietly re-fetch its data after a native sync changed something on the server (F4c).
 * The main activity sets [listener] while it is resumed (it runs `AhiDatos.refrescar()` in the WebView); with no page open nothing happens.
 */
object DataRefresh {
    @Volatile var listener: (() -> Unit)? = null

    @Volatile private var stale = false

    /** Something changed on the server while another screen covers the page: re-fetch now if it is showing, else when it comes back. */
    fun pending() {
        val open = listener
        if (open != null) open() else stale = true
    }

    /** True once after [pending] with no page showing. */
    fun takePending(): Boolean = stale.also { stale = false }

    /** Only a run that uploaded or deleted something (or new resting heart rate, sleep or HRV) changes what the page shows. */
    fun changedData(result: RunResult): Boolean = result is RunResult.Done && (result.sent > 0 || result.deleted > 0 || result.resting > 0 || result.sleep)

    fun afterRun(result: RunResult) {
        if (changedData(result)) listener?.invoke()
    }
}
