package com.ahilallevas.app.sources

import java.time.Instant

/** Which sources are in the tree, and in what order (docs/PLAN_ARBOL.md section 1). Pure. */
object SourceList {
    /** The source an origin is, only when its app is known for sure; packages that do not name a watch are none. */
    fun detected(origin: String): RunSource? {
        if (origin in PathEntry.NOT_A_WATCH) return null
        val app = ConnectModel.knownApp(origin) ?: return null
        return RunSource.entries.find { it.app == app }
    }

    /**
     * The ones the server already got (newest first), then the ones added by hand (oldest first), then the ones only the
     * phone knows of: with a run in the test read ([seen], newest first) or uploaded from here ([uploaded]). One that does
     * not work on [platform] is never next to others; it shows alone when it is all there is and it is the [focused] one.
     * One taken out of the tree ([removed], with when) stays out until a run newer than that is seen.
     */
    fun of(
        added: List<RunSource>,
        arrived: Map<RunSource, Instant> = emptyMap(),
        seen: Map<RunSource, Instant> = emptyMap(),
        uploaded: List<RunSource> = emptyList(),
        focused: RunSource? = null,
        platform: PathPlatform = PathPlatform.ANDROID,
        removed: Map<RunSource, Instant> = emptyMap(),
    ): List<RunSource> {
        fun back(source: RunSource): Boolean {
            val at = removed[source] ?: return true
            return listOfNotNull(arrived[source], seen[source]).any { it.isAfter(at) }
        }
        fun newestFirst(found: Map<RunSource, Instant>) = found.entries.sortedByDescending { it.value }.map { it.key }
        val list = (newestFirst(arrived) + added + newestFirst(seen) + uploaded).distinct().filter { it.worksOn(platform) && back(it) }
        if (list.isEmpty() && focused != null && !focused.worksOn(platform)) return listOf(focused)
        return list
    }

    /** An unknown package proves a watch only when it is the one watch of the tree. */
    fun onlyWatch(list: List<RunSource>): Boolean = list.count { it.isWatch } <= 1
}
