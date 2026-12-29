package com.ahilallevas.app

import com.ahilallevas.app.sources.DistancePiece
import com.ahilallevas.app.sources.DistancePieces
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant

/** Only Android needs it (Health Connect's totals skip the apps outside its priority list). */
class DistancePiecesTest {
    private val t0 = Instant.ofEpochSecond(1_800_000_000)
    private fun piece(from: Long, to: Long, meters: Double) = DistancePiece(t0.plusSeconds(from), t0.plusSeconds(to), meters)
    private fun total(vararg p: DistancePiece) = DistancePieces.total(p.toList(), t0, t0.plusSeconds(1000))

    @Test fun piecesAddUp() = assertEquals(1500.0, total(piece(500, 1000, 700.0), piece(0, 500, 800.0))!!, 0.01)

    @Test fun overlappingPiecesCountOnce() {
        assertEquals(1000.0, total(piece(0, 1000, 1000.0), piece(0, 1000, 1000.0))!!, 0.01)
        assertEquals(1000.0, total(piece(0, 1000, 1000.0), piece(200, 400, 300.0))!!, 0.01)
        assertEquals(1500.0, total(piece(0, 500, 500.0), piece(0, 1000, 2000.0))!!, 0.01)
    }

    @Test fun onlyThePartInsideTheWorkoutCounts() = assertEquals(500.0, total(piece(-500, 500, 1000.0))!!, 0.01)

    @Test fun nothingIsNotZero() {
        assertNull(total())
        assertNull(total(piece(0, 500, 0.0)))
        assertNull(total(piece(2000, 3000, 500.0)))
    }
}
