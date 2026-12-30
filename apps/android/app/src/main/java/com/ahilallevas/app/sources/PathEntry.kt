package com.ahilallevas.app.sources

/** What an older version knew about what the person runs with. */
object PathEntry {
    /** Packages that say which app writes but not which watch the person wears. */
    val NOT_A_WATCH = setOf("com.google.android.apps.fitness", "com.google.android.apps.healthdata")

    /**
     * Someone connected by an older version never picked: when what they uploaded points to exactly one known app or watch,
     * that is it. Null = nothing is assumed. Nothing about the connection changes either way.
     */
    fun inferred(connected: Boolean, origins: List<String>): RunSource? {
        if (!connected) return null
        val found = origins.filterNot { it in NOT_A_WATCH }
            .mapNotNull { origin -> ConnectModel.knownApp(origin) }
            .mapNotNull { app -> RunSource.entries.find { it.app == app } }
            .distinct()
        return found.singleOrNull()
    }
}
