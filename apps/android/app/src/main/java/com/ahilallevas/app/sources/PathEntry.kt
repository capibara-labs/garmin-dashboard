package com.ahilallevas.app.sources

/** How the screen opens, from the web's settings row (`AhiApp.conectarReloj`) or the first start. */
object PathEntry {
    /** Packages that say which app writes but not which watch the person wears. */
    private val NOT_A_WATCH = setOf("com.google.android.apps.fitness", "com.google.android.apps.healthdata")

    /**
     * Someone connected by an older version never picked: when what they uploaded points to exactly one known app or watch,
     * that is it. Null = ask. Nothing about the connection changes either way.
     */
    fun inferred(connected: Boolean, origins: List<String>): RunSource? {
        if (!connected) return null
        val found = origins.filterNot { it in NOT_A_WATCH }
            .mapNotNull { origin -> ConnectModel.knownApp(origin) }
            .mapNotNull { app -> RunSource.entries.find { it.app == app } }
            .distinct()
        return found.singleOrNull()
    }

    /**
     * The question shows first on the first start (except when connecting again with a known choice) and whenever nothing is
     * picked. From settings with a choice the screen opens straight on the picture.
     */
    fun startsOnQuestion(offer: Boolean, reconnect: Boolean, source: RunSource?): Boolean = source == null || (offer && !reconnect)
}
