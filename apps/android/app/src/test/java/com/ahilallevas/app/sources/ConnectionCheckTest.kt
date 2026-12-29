package com.ahilallevas.app.sources

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant

/** Twin of iOS `ConnectionCheckTests.swift`. */
class ConnectionCheckTest {
    private val garmin = "com.garmin.android.apps.connectmobile"
    private val other = "com.sec.android.app.shealth"
    private val day = Instant.ofEpochSecond(1_800_000_000)

    private fun read(vararg apps: String) =
        TestRead(workouts = apps.size, apps = apps.toList(), latest = apps.withIndex().associate { (i, app) -> app to day.plusSeconds(i * 60L) })

    @Test
    fun everythingWorksOnceAWorkoutArrived() {
        val c = ConnectionCheck.of(true, WatchBrand.GARMIN, read(garmin, other), ServerAnswer.OK, listOf(garmin))
        assertEquals(CheckStep.entries.associateWith { CheckMark.OK }, c.marks)
        assertEquals(CheckOutcome.WORKS, c.outcome)
        assertEquals(garmin, c.lastApp)   // the newer workout of another app is not the watch's
        assertEquals(day, c.lastDate)
    }

    @Test
    fun withoutWorkoutsArrivedTheConnectionWorksButWaits() {
        val c = ConnectionCheck.of(true, null, read(garmin), ServerAnswer.OK, emptyList())
        assertEquals(CheckMark.WAITING, c.marks[CheckStep.ARRIVED])
        assertEquals(CheckOutcome.WAITING, c.outcome)
    }

    @Test
    fun notConnectedOnlyAsksToConnect() {
        val c = ConnectionCheck.of(false, WatchBrand.GARMIN, null, null, emptyList())
        assertEquals(listOf(CheckMark.MISSING, CheckMark.BLOCKED, CheckMark.BLOCKED, CheckMark.BLOCKED), CheckStep.entries.map { c.marks[it] })
        assertEquals(CheckOutcome.BROKEN, c.outcome)
    }

    @Test
    fun aPhoneWithoutTheWatchWorkoutsIsMissingEvenIfSomeArrivedBefore() {
        val none = ConnectionCheck.of(true, WatchBrand.GARMIN, TestRead(), ServerAnswer.OK, listOf(garmin))
        assertEquals(CheckMark.MISSING, none.marks[CheckStep.WATCH])
        assertEquals(CheckOutcome.BROKEN, none.outcome)
        val others = ConnectionCheck.of(true, WatchBrand.GARMIN, read(other), ServerAnswer.OK, emptyList())
        assertEquals(WatchVerdict.OtherApps(listOf(other)), others.verdict)
        assertEquals(CheckMark.MISSING, others.marks[CheckStep.WATCH])
        assertNull(others.lastApp)
    }

    @Test
    fun aWalkWithoutDistanceIsExplained() {
        val c = ConnectionCheck.of(true, WatchBrand.GARMIN, read(garmin).copy(withoutDistance = setOf(garmin)), ServerAnswer.OK, emptyList())
        assertEquals(true, c.lastWithoutDistance)
        assertEquals(CheckMark.MISSING, c.marks[CheckStep.WATCH])
        assertEquals(CheckOutcome.BROKEN, c.outcome)
    }

    @Test
    fun anyServerProblemIsMissing() {
        for (answer in listOf(ServerAnswer.OFFLINE, ServerAnswer.REJECTED, ServerAnswer.DOWN, null)) {
            val c = ConnectionCheck.of(true, WatchBrand.GARMIN, read(garmin), answer, listOf(garmin))
            assertEquals(CheckMark.MISSING, c.marks[CheckStep.SERVER])
            assertEquals(CheckOutcome.BROKEN, c.outcome)
        }
    }
}
