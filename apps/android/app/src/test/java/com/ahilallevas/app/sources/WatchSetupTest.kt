package com.ahilallevas.app.sources

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class WatchSetupTest {
    @Test fun onlyAWatchWithItsOwnAppShowsTheGuide() {
        for (brand in WatchBrand.entries) assertEquals(SetupStage.GUIDE, WatchSetup.afterPicking(brand))
    }

    @Test fun aWatchOfTheOtherPhoneCannotConnect() {
        assertEquals(listOf(WatchBrand.APPLE), WatchBrand.entries.filter { !it.canConnect })
    }

    @Test fun stepsAreCountedToTheTest() {
        assertEquals(SetupPosition(2, 3), WatchSetup.permissionsPosition)
        assertEquals(SetupPosition(3, 3), WatchSetup.testPosition)
    }

    @Test fun onlyAWorkoutThatArrivedProvesTheConnection() {
        assertFalse(WatchSetup.proven(emptyList()))
        assertTrue(WatchSetup.proven(listOf("com.garmin.android.apps.connectmobile")))
    }

    private val garmin = "com.garmin.android.apps.connectmobile"
    private val samsung = "com.sec.android.app.shealth"

    @Test fun workoutsOfTheWatchAppInHealthProveBothPermissions() {
        val read = TestRead(workouts = 3, apps = listOf(garmin, samsung))
        assertEquals(WatchVerdict.Seen(listOf(garmin)), WatchSetup.verdict(WatchBrand.GARMIN, emptyList(), read))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(WatchBrand.SAMSUNG, emptyList(), read))
        assertTrue(WatchSetup.done(WatchVerdict.Seen(listOf(garmin))))
    }

    @Test fun workoutsOfOtherAppsOnlySayTheWatchAppIsNotSaving() {
        val read = TestRead(workouts = 2, apps = listOf(samsung))
        assertEquals(WatchVerdict.OtherApps(listOf(samsung)), WatchSetup.verdict(WatchBrand.GARMIN, emptyList(), read))
        assertFalse(WatchSetup.done(WatchVerdict.OtherApps(listOf(samsung))))
    }

    @Test fun anUnknownAppCountsForTheWatch() {
        val read = TestRead(workouts = 1, apps = listOf("com.example.newname"))
        assertEquals(WatchVerdict.Seen(listOf("com.example.newname")), WatchSetup.verdict(WatchBrand.GARMIN, emptyList(), read))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(WatchBrand.OTHER, emptyList(), TestRead(workouts = 1, apps = listOf(samsung))))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(null, emptyList(), TestRead(workouts = 1, apps = listOf(samsung))))
    }

    @Test fun anUploadedWorkoutWinsAndNothingReadIsNothing() {
        assertEquals(WatchVerdict.Arrived(listOf(garmin)), WatchSetup.verdict(WatchBrand.GARMIN, listOf(garmin), null))
        assertEquals(WatchVerdict.Reading, WatchSetup.verdict(WatchBrand.GARMIN, emptyList(), null))
        assertEquals(WatchVerdict.Nothing, WatchSetup.verdict(WatchBrand.GARMIN, emptyList(), TestRead()))
        assertFalse(WatchSetup.done(WatchVerdict.Nothing))
        assertFalse(WatchSetup.done(WatchVerdict.Reading))
    }
}
