package com.ahilallevas.app.sources

/** Where the path watch → Health Connect → this app stands, from what was uploaded and what the test read sees in Health Connect. */
sealed class WatchVerdict {
    /** The test read has not answered yet. */
    data object Reading : WatchVerdict()
    /** A workout was uploaded: the whole path works. The apps it came from. */
    data class Arrived(val apps: List<String>) : WatchVerdict()
    /** Nothing uploaded yet, but Health Connect holds workouts of the watch's app and we can read them: both permissions work. */
    data class Seen(val apps: List<String>) : WatchVerdict()
    /** Health Connect holds workouts, but only of other known apps: the watch's own app is not saving there. */
    data class OtherApps(val apps: List<String>) : WatchVerdict()
    /** No workout of the last 30 days can be read. */
    data object Nothing : WatchVerdict()
}

object WatchSetup {
    /** Only a workout of the chosen app proves the path: what another app sends says nothing about this one. */
    fun proven(source: RunSource?, origins: List<String>): List<String> = origins.filter { source?.counts(it) ?: true }

    fun verdict(source: RunSource?, origins: List<String>, read: TestRead?): WatchVerdict {
        val arrived = proven(source, origins)
        if (arrived.isNotEmpty()) return WatchVerdict.Arrived(arrived)
        if (read == null) return WatchVerdict.Reading
        if (read.workouts == 0) return WatchVerdict.Nothing
        val own = proven(source, read.apps)
        return if (own.isEmpty()) WatchVerdict.OtherApps(read.apps) else WatchVerdict.Seen(own)
    }

    /** The connection is done: nothing left for the person to do. */
    fun done(verdict: WatchVerdict): Boolean = verdict is WatchVerdict.Arrived || verdict is WatchVerdict.Seen
}
