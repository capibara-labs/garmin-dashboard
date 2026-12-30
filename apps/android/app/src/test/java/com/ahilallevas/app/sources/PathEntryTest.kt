package com.ahilallevas.app.sources

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PathEntryTest {
    private val garmin = "com.garmin.android.apps.connectmobile"

    @Test fun fromSettingsWithAChoiceItOpensOnThePicture() {
        for (source in RunSource.entries) assertFalse(PathEntry.startsOnQuestion(offer = false, reconnect = false, source = source))
        assertTrue(PathEntry.startsOnQuestion(offer = false, reconnect = false, source = null))
    }

    @Test fun theFirstStartAsksUnlessItIsConnectingAgain() {
        assertTrue(PathEntry.startsOnQuestion(offer = true, reconnect = false, source = RunSource.GARMIN))
        assertFalse(PathEntry.startsOnQuestion(offer = true, reconnect = true, source = RunSource.GARMIN))
        assertTrue(PathEntry.startsOnQuestion(offer = true, reconnect = true, source = null))
    }

    @Test fun anOlderConnectionWithOneKnownOriginNeedsNoQuestion() {
        assertEquals(RunSource.GARMIN, PathEntry.inferred(true, listOf(garmin)))
        assertEquals(RunSource.GARMIN, PathEntry.inferred(true, listOf("com.example.app", garmin, garmin)))
        assertEquals(RunSource.STRAVA, PathEntry.inferred(true, listOf("com.strava")))
        assertEquals(RunSource.PIXEL, PathEntry.inferred(true, listOf("com.fitbit.FitbitMobile")))
    }

    @Test fun otherwiseItAsks() {
        assertNull(PathEntry.inferred(true, emptyList()))
        assertNull(PathEntry.inferred(true, listOf("com.example.app")))
        assertNull(PathEntry.inferred(true, listOf(garmin, "com.strava")))
        assertNull(PathEntry.inferred(true, listOf("com.google.android.apps.fitness")))
        assertNull(PathEntry.inferred(false, listOf(garmin)))
    }
}
