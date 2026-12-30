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
        assertTrue(WatchSetup.proven(RunSource.GARMIN, emptyList()).isEmpty())
        assertEquals(listOf(garmin), WatchSetup.proven(RunSource.GARMIN, listOf(garmin)))
    }

    private val garmin = "com.garmin.android.apps.connectmobile"
    private val samsung = "com.sec.android.app.shealth"

    /** A run that arrived from another app says nothing about the chosen one. */
    @Test fun whatArrivedFromAnotherAppDoesNotProveTheChosenOne() {
        val read = TestRead()
        assertEquals(WatchVerdict.Nothing, WatchSetup.verdict(RunSource.SAMSUNG, listOf(garmin), read))
    }

    @Test fun workoutsOfTheWatchAppInHealthProveBothPermissions() {
        val read = TestRead(workouts = 3, apps = listOf(garmin, samsung))
        assertEquals(WatchVerdict.Seen(listOf(garmin)), WatchSetup.verdict(RunSource.GARMIN, emptyList(), read))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(RunSource.SAMSUNG, emptyList(), read))
        assertTrue(WatchSetup.done(WatchVerdict.Seen(listOf(garmin))))
    }

    @Test fun workoutsOfOtherAppsOnlySayTheWatchAppIsNotSaving() {
        val read = TestRead(workouts = 2, apps = listOf(samsung))
        assertEquals(WatchVerdict.OtherApps(listOf(samsung)), WatchSetup.verdict(RunSource.GARMIN, emptyList(), read))
        assertFalse(WatchSetup.done(WatchVerdict.OtherApps(listOf(samsung))))
    }

    @Test fun anUnknownAppCountsForTheWatch() {
        val read = TestRead(workouts = 1, apps = listOf("com.example.newname"))
        assertEquals(WatchVerdict.Seen(listOf("com.example.newname")), WatchSetup.verdict(RunSource.GARMIN, emptyList(), read))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(RunSource.OTHER, emptyList(), TestRead(workouts = 1, apps = listOf(samsung))))
        assertEquals(WatchVerdict.Seen(listOf(samsung)), WatchSetup.verdict(null, emptyList(), TestRead(workouts = 1, apps = listOf(samsung))))
    }

    @Test fun stravaAndAdidasOnlyCountTheirOwnPackage() {
        val apps = listOf(garmin, "com.strava", "com.runtastic.android", "com.example.newname", "com.stravaclone")
        assertEquals(listOf("com.strava"), WatchSetup.proven(RunSource.STRAVA, apps))
        assertEquals(listOf("com.runtastic.android"), WatchSetup.proven(RunSource.ADIDAS, apps))
        assertEquals(listOf(garmin, "com.example.newname", "com.stravaclone"), WatchSetup.proven(RunSource.GARMIN, apps))
        assertEquals(listOf(garmin, "com.example.newname", "com.stravaclone"), WatchSetup.proven(RunSource.OTHER, apps))
    }

    /** The choice installed apps have stored is the constant name. */
    @Test fun storedChoicesAreStillRead() {
        for (name in listOf("GARMIN", "SAMSUNG", "PIXEL", "HUAWEI", "XIAOMI", "AMAZFIT", "POLAR", "COROS", "SUUNTO", "APPLE", "OTHER")) {
            assertEquals(name, RunSource.of(name)?.name)
        }
    }

    @Test fun anUploadedWorkoutWinsAndNothingReadIsNothing() {
        assertEquals(WatchVerdict.Arrived(listOf(garmin)), WatchSetup.verdict(RunSource.GARMIN, listOf(garmin), null))
        assertEquals(WatchVerdict.Reading, WatchSetup.verdict(RunSource.GARMIN, emptyList(), null))
        assertEquals(WatchVerdict.Nothing, WatchSetup.verdict(RunSource.GARMIN, emptyList(), TestRead()))
        assertFalse(WatchSetup.done(WatchVerdict.Nothing))
        assertFalse(WatchSetup.done(WatchVerdict.Reading))
    }
}
