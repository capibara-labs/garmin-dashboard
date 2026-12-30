package com.ahilallevas.app.sources

import java.time.Instant

/** What the server said to «would you accept an upload of this phone?». */
enum class ServerAnswer { OK, OFFLINE, REJECTED, DOWN }

/** The links of the chain, in the order the data travels. */
enum class CheckStep { CONNECTED, WATCH, SERVER, ARRIVED }

enum class CheckMark {
    OK,
    /** The person (or the server) has something to fix here. */
    MISSING,
    /** Nothing wrong: the next workout will tell. */
    WAITING,
    /** An earlier link is missing, so this one was not tried. */
    BLOCKED,
}

enum class CheckOutcome { WORKS, WAITING, BROKEN }

/** The result of «Test my connection»: every link tried for real, one by one. Port of iOS `ConnectionCheck`. */
data class ConnectionCheck(
    val marks: Map<CheckStep, CheckMark>,
    val verdict: WatchVerdict,
    val server: ServerAnswer?,
    /** The newest workout the phone holds of the watch's app. */
    val lastApp: String?,
    val lastDate: Instant?,
    /** That workout is a run or walk without distance, so it is not counted. */
    val lastWithoutDistance: Boolean,
    val arrivedApps: List<String>,
) {
    val outcome: CheckOutcome
        get() = when {
            CheckMark.MISSING in marks.values -> CheckOutcome.BROKEN
            CheckMark.WAITING in marks.values -> CheckOutcome.WAITING
            else -> CheckOutcome.WORKS
        }

    companion object {
        /** [read] = null without the workouts permission; [server] = null when there was no connection to ask with. */
        fun of(connected: Boolean, source: RunSource?, read: TestRead?, server: ServerAnswer?, origins: List<String>): ConnectionCheck {
            // Judged without what arrived before: the question is whether the phone sees the watch today.
            val verdict = WatchSetup.verdict(source, emptyList(), read)
            val arrived = WatchSetup.proven(source, origins)
            val last = (verdict as? WatchVerdict.Seen)?.apps?.mapNotNull { app -> read?.latest?.get(app)?.let { app to it } }?.maxByOrNull { it.second }
            val noDistance = last != null && read?.withoutDistance?.contains(last.first) == true
            val marks = mapOf(
                CheckStep.CONNECTED to if (connected && read != null) CheckMark.OK else CheckMark.MISSING,
                CheckStep.WATCH to when {
                    read == null -> CheckMark.BLOCKED
                    verdict is WatchVerdict.Seen && !noDistance -> CheckMark.OK
                    else -> CheckMark.MISSING
                },
                CheckStep.SERVER to when {
                    !connected -> CheckMark.BLOCKED
                    server == ServerAnswer.OK -> CheckMark.OK
                    else -> CheckMark.MISSING
                },
                CheckStep.ARRIVED to when {
                    !connected -> CheckMark.BLOCKED
                    arrived.isEmpty() -> CheckMark.WAITING
                    else -> CheckMark.OK
                },
            )
            return ConnectionCheck(marks, verdict, server, last?.first, last?.second, noDistance, arrived)
        }
    }
}
