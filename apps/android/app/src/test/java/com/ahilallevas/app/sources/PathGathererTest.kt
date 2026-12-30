package com.ahilallevas.app.sources

import androidx.health.connect.client.records.ExerciseSessionRecord as E
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset

class PathGathererTest {
    private val now = Instant.parse("2026-12-30T15:00:00Z")
    private val connectedAt = now.minusSeconds(86_400)
    private val strava = "com.strava"
    private val garmin = "com.garmin.android.apps.connectmobile"

    private fun session(origin: String, end: Instant, type: Int = E.EXERCISE_TYPE_RUNNING) =
        HcSession("$origin$end", end.minusSeconds(1800), end, ZoneOffset.UTC, ZoneOffset.UTC, type, origin)

    private fun read(vararg sessions: HcSession, source: RunSource = RunSource.STRAVA, distance: Boolean = false): TestRead = runBlocking {
        val hc = object : HcGateway by FakeHc().also({ it.all = sessions.toList() }) {
            override suspend fun hasDistance(origin: String, from: Instant, to: Instant) = distance
        }
        TestRead.run(hc, Permissions.ALL, now, ZoneId.of("UTC"), listOf(source, RunSource.ADIDAS))
    }

    private fun state(read: TestRead?, llegada: Llegada? = null, answered: Boolean = true, runOrigins: List<String> = emptyList()) =
        PhoneState(
            source = RunSource.STRAVA, now = now, installed = true, claimedAt = connectedAt, granted = Permissions.ALL, connected = true,
            connectedAt = connectedAt, read = read, llegada = llegada, serverAnswered = answered, runOrigins = runOrigins,
            lastSuccess = now.minusSeconds(60),
        )

    private fun llegada(end: Instant, counts: Boolean = true) = Llegada(strava, 5.0, 1800, end, counts, null)

    @Test fun theNewestRunIsOfTheChosenAppAndNotTheGymSessionAfterIt() {
        val end = now.minusSeconds(600)
        val facts = PathGatherer.facts(
            state(read(session(strava, end), session(strava, now.minusSeconds(60), E.EXERCISE_TYPE_YOGA), session(garmin, now.minusSeconds(30)))),
        )
        assertEquals(OwnRun(afterConnect = true, noDistance = false, minutes = 10), facts.own)
        assertFalse(facts.others)
        assertEquals(PathCase.ON_THE_WAY, ConnectionPath.of(facts).case)
    }

    @Test fun runsOfAnotherAppOnlyAreNotProof() {
        val facts = PathGatherer.facts(state(read(session(garmin, now.minusSeconds(600))), runOrigins = listOf(garmin)))
        assertNull(facts.own)
        assertNull(facts.arrived)
        // Runs of Garmin are never in the way of adding another one; once the server had Strava, its step is not asked again.
        assertEquals(PathCase.WAITING, ConnectionPath.of(facts).case)
        val added = state(read(session(garmin, now.minusSeconds(600)))).copy(claimedAt = null)
        assertEquals(PathCase.STEP1, ConnectionPath.of(PathGatherer.facts(added)).case)
        assertTrue(PathGatherer.facts(added.copy(llegada = llegada(now.minusSeconds(600)))).claimed)
    }

    @Test fun distanceAloneIsAskedOnlyWithoutSessionsOfTheApp() {
        val adidas = "com.runtastic.android"
        // One read answers for every source asked about.
        assertEquals(setOf(strava, adidas), read(distance = true).distanceOnly)
        assertEquals(setOf(adidas), read(session(strava, now, E.EXERCISE_TYPE_YOGA), distance = true).distanceOnly)
        assertEquals(setOf(adidas), read(source = RunSource.OTHER, distance = true).distanceOnly)
        assertTrue(PathGatherer.facts(state(read(distance = true))).distanceOnly)
        assertFalse(PathGatherer.facts(state(read(session(strava, now), distance = true))).distanceOnly)
    }

    @Test fun whatTheServerHasIsTheSameRunOrAnOlderOne() {
        val end = now.minusSeconds(600)
        val same = PathGatherer.facts(state(read(session(strava, end)), llegada(end.plusSeconds(40))))
        assertEquals(Arrived(counts = true, older = false, minutes = 9), same.arrived)
        val older = PathGatherer.facts(state(read(session(strava, end)), llegada(end.minusSeconds(7200))))
        assertEquals(Arrived(counts = true, older = true, minutes = 130), older.arrived)
    }

    @Test fun thePhonesOwnUploadCountsOnlyWhileTheServerDoesNotAnswer() {
        val read = read(session(strava, now.minusSeconds(600)))
        assertNull(PathGatherer.facts(state(read, runOrigins = listOf(strava))).arrived)
        assertEquals(Arrived(counts = true), PathGatherer.facts(state(read, answered = false, runOrigins = listOf(strava))).arrived)
    }

    @Test fun iRanLastsADayAndGoesWithARunNewerThanTheOneKnownThen() {
        val old = now.minusSeconds(90_000)
        val tapped = state(read(session(strava, old))).copy(ranAt = now.minusSeconds(3600), ranNewest = old)
        assertTrue(PathGatherer.facts(tapped).ran)   // the run that was already there changes nothing
        assertEquals(PathCase.RAN_NOT_SEEN, ConnectionPath.of(PathGatherer.facts(tapped)).case)
        assertFalse(PathGatherer.facts(tapped.copy(ranAt = now.minusSeconds(25 * 3600))).ran)
        assertFalse(PathGatherer.facts(tapped.copy(read = read(session(strava, now.minusSeconds(600))))).ran)
        assertFalse(PathGatherer.facts(tapped.copy(llegada = llegada(now.minusSeconds(600)))).ran)
    }

    @Test fun iRanWithNothingKnownGoesWithTheFirstRunSeen() {
        val empty = state(read()).copy(ranAt = now.minusSeconds(3600))
        assertTrue(PathGatherer.facts(empty).ran)
        assertFalse(PathGatherer.facts(empty.copy(read = read(session(strava, now.minusSeconds(600))))).ran)
    }

    @Test fun whatIsKnownWhenTappingIsTheNewerOfThePhoneAndTheServer() {
        val phone = now.minusSeconds(7200)
        val there = now.minusSeconds(600)
        assertEquals(phone, PathGatherer.newestKnown(state(read(session(strava, phone)))))
        assertEquals(there, PathGatherer.newestKnown(state(read(session(strava, phone)), llegada(there))))
        assertNull(PathGatherer.newestKnown(state(read(session(garmin, phone)))))
    }

    @Test fun permissions() {
        assertEquals(PathPermission.NONE, PathGatherer.permission(emptySet(), connected = false, refused = false))
        assertEquals(PathPermission.DENIED, PathGatherer.permission(emptySet(), connected = false, refused = true))
        assertEquals(PathPermission.DENIED, PathGatherer.permission(setOf(Kind.SLEEP.permission), connected = true, refused = false))
        assertEquals(PathPermission.NO_DISTANCE, PathGatherer.permission(setOf(Kind.SESSION.permission), connected = true, refused = false))
        assertEquals(PathPermission.OK, PathGatherer.permission(Permissions.ALL, connected = true, refused = false))
    }

    @Test fun theServerAnswerWinsOverTheLastSyncError() {
        assertEquals(PathServer.OK, PathGatherer.server(ServerAnswer.OK, "red"))
        assertEquals(PathServer.OFFLINE, PathGatherer.server(null, "red"))
        assertEquals(PathServer.SESSION, PathGatherer.server(null, "sesion"))
        assertEquals(PathServer.DOWN, PathGatherer.server(null, "http_503"))
        assertNull(PathGatherer.server(null, "http_422_x"))
        assertNull(PathGatherer.server(null, null))
    }

    @Test fun theStoreKeepsTheChoiceAndForgetsTheAccount() {
        val kv = mutableMapOf<String, String?>()
        val choice = mutableMapOf<String, String?>("watch_brand" to "GARMIN")
        val store = PathStore(map(kv), map(choice))
        assertEquals(RunSource.GARMIN, store.source)
        store.claim(RunSource.GARMIN, now)
        store.setLlegada(RunSource.GARMIN, llegada(now, counts = false))
        store.ran(RunSource.GARMIN, now, now.minusSeconds(60))
        assertEquals(now.minusSeconds(60), store.ranNewest(RunSource.GARMIN))
        store.queue = List(30) { "r$it" }
        assertEquals(20, store.queue.size)
        assertEquals("r29", store.queue.last())
        assertEquals(false, store.llegada(RunSource.GARMIN)?.counts)
        assertNull(store.llegada(RunSource.STRAVA))
        store.clearAccount()
        assertEquals(RunSource.GARMIN, store.source)
        assertNull(store.claimedAt(RunSource.GARMIN))
        assertNull(store.llegada(RunSource.GARMIN))
        assertTrue(store.queue.isEmpty())
        assertNull(store.ranAt(RunSource.GARMIN))
        assertNull(store.ranNewest(RunSource.GARMIN))
    }

    private fun map(m: MutableMap<String, String?>) = object : KeyValue {
        override fun get(key: String) = m[key]
        override fun set(key: String, value: String?) { m[key] = value }
    }
}
