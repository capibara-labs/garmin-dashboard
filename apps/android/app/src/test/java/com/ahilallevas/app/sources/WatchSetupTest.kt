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
}
