package com.ahilallevas.app.sources

import java.time.Duration
import java.time.Instant

/** What was read on the phone, before it becomes [PathFacts]. */
data class PhoneState(
    val source: RunSource?,
    val now: Instant,
    val health: PathHealth = PathHealth.OK,
    val installed: Boolean? = null,
    val claimedAt: Instant? = null,
    val granted: Set<String> = emptySet(),
    val refused: Boolean = false,
    val connected: Boolean = false,
    val connectedAt: Instant? = null,
    /** The test read; null = it has not answered. */
    val read: TestRead? = null,
    /** What the last real exchange with the server said; null = nothing is known. */
    val server: PathServer? = null,
    /** What the server last said it has of the chosen app. */
    val llegada: Llegada? = null,
    /** The server answered this time: then only what it said counts as arrived. */
    val serverAnswered: Boolean = false,
    val runOrigins: List<String> = emptyList(),
    val lastSuccess: Instant? = null,
    val ranAt: Instant? = null,
    /** The end of the newest run known when the person said they ran; null = none was known. */
    val ranNewest: Instant? = null,
    /** No other watch is in the tree: an unknown package can then be this one. */
    val onlyWatch: Boolean = true,
)

/** The pure step from what the phone holds to the facts of the path. */
object PathGatherer {
    /** «I ran and it does not show» is forgotten after this. */
    val RAN_FOR: Duration = Duration.ofHours(24)

    /** The server rounds to minutes: a run that ends this close to the one it has is the same one. */
    private val SAME_RUN: Duration = Duration.ofMinutes(5)

    fun permission(granted: Set<String>, connected: Boolean, refused: Boolean): PathPermission = when {
        Kind.SESSION.permission !in granted -> if (connected || refused) PathPermission.DENIED else PathPermission.NONE
        Kind.DISTANCE.permission !in granted -> PathPermission.NO_DISTANCE
        else -> PathPermission.OK
    }

    /** What the test of the connection answered, or else what the last sync failed with. */
    fun server(answer: ServerAnswer?, lastError: String?): PathServer? = when (answer) {
        ServerAnswer.OK -> PathServer.OK
        ServerAnswer.OFFLINE -> PathServer.OFFLINE
        ServerAnswer.DOWN -> PathServer.DOWN
        ServerAnswer.REJECTED -> PathServer.REJECTED
        null -> when (ConnectModel.errorKind(lastError)) {
            ErrorKind.NETWORK -> PathServer.OFFLINE
            ErrorKind.SESSION -> PathServer.SESSION
            ErrorKind.SERVER, ErrorKind.LIMIT -> PathServer.DOWN
            else -> null
        }
    }

    /** The newest run or walk of this source's app. */
    fun newest(source: RunSource, read: TestRead, onlyWatch: Boolean = true): RunSeen? =
        read.runs.filterKeys { source.counts(it, onlyWatch) }.values.maxByOrNull { it.end }

    /** The end of the newest run of this source that the phone or the server has. */
    fun newestKnown(s: PhoneState): Instant? {
        val source = s.source ?: return null
        return listOfNotNull(s.read?.let { newest(source, it, s.onlyWatch)?.end }, s.llegada?.endedAt).maxOrNull()
    }

    /** «I ran» holds for a day, until a run newer than the ones known then is seen. */
    private fun stillRan(s: PhoneState): Boolean {
        val at = s.ranAt ?: return false
        if (Duration.between(at, s.now) >= RAN_FOR) return false
        val newest = newestKnown(s) ?: return true
        val before = s.ranNewest ?: return false
        return !newest.isAfter(before.plus(SAME_RUN))
    }

    fun facts(s: PhoneState): PathFacts {
        val source = s.source ?: return PathFacts(
            source = null, health = s.health, permission = permission(s.granted, s.connected, s.refused),
            background = Permissions.BACKGROUND in s.granted, connected = s.connected, read = s.read != null, server = s.server,
        )
        val run = s.read?.let { newest(source, it, s.onlyWatch) }
        val own = run?.let {
            OwnRun(
                afterConnect = s.connectedAt != null && it.end.isAfter(s.connectedAt),
                noDistance = it.withoutDistance,
                minutes = maxOf(0, Duration.between(it.end, s.now).toMinutes()),
            )
        }
        val arrived = arrived(s, source, run, own)
        return PathFacts(
            source = source,
            health = s.health,
            installed = s.installed,
            // What the server once got from it proves its own step was done: it is never asked for again.
            claimed = s.claimedAt != null || s.llegada != null,
            permission = permission(s.granted, s.connected, s.refused),
            background = Permissions.BACKGROUND in s.granted,
            connected = s.connected,
            read = s.read != null,
            own = own,
            others = own == null && s.read?.runs?.keys?.any { !source.counts(it, s.onlyWatch) } == true,
            distanceOnly = s.read != null && source.pkg in s.read.distanceOnly && s.read.apps.none { source.counts(it, s.onlyWatch) },
            server = s.server,
            arrived = arrived,
            ran = stillRan(s),
        )
    }

    private fun arrived(s: PhoneState, source: RunSource, run: RunSeen?, own: OwnRun?): Arrived? {
        val news = own?.afterConnect == true
        s.llegada?.let { there ->
            return Arrived(
                there.counts, older = news && run!!.end.isAfter(there.endedAt.plus(SAME_RUN)),
                minutes = maxOf(0, Duration.between(there.endedAt, s.now).toMinutes()),
            )
        }
        // The server does not answer, but this phone did upload a run of this app.
        if (s.serverAnswered || s.runOrigins.none { source.counts(it, s.onlyWatch) }) return null
        return Arrived(counts = true, older = news && s.lastSuccess != null && run!!.end.isAfter(s.lastSuccess))
    }
}
