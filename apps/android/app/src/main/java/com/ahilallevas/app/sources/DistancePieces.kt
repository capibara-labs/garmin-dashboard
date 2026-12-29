package com.ahilallevas.app.sources

import java.time.Duration
import java.time.Instant

data class DistancePiece(val start: Instant, val end: Instant, val meters: Double)

/** Adds up the distance records of one app inside a workout. */
object DistancePieces {
    /** Each piece counts only for the time inside [from]..[to] that no earlier piece covered, so overlapping records are not counted twice. */
    fun total(pieces: List<DistancePiece>, from: Instant, to: Instant): Double? {
        var covered = from
        var meters = 0.0
        for (p in pieces.sortedWith(compareBy({ it.start }, { it.end }))) {
            val length = Duration.between(p.start, p.end).toMillis()
            val start = maxOf(p.start, covered)
            val end = minOf(p.end, to)
            if (length <= 0 || !end.isAfter(start)) continue
            meters += p.meters * Duration.between(start, end).toMillis() / length
            covered = end
        }
        return meters.takeIf { it > 0 }
    }
}
