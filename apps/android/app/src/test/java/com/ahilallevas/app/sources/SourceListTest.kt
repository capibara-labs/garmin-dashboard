package com.ahilallevas.app.sources

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

/** Which sources are in the tree, and what is kept of each one across versions and sign outs. */
class SourceListTest {
    private val now = Instant.parse("2026-12-30T15:00:00Z")
    private val garmin = RunSource.GARMIN
    private val adidas = RunSource.ADIDAS
    private val strava = RunSource.STRAVA
    private val garminApp = "com.garmin.android.apps.connectmobile"

    private fun ago(seconds: Long) = now.minusSeconds(seconds)

    @Test fun whatArrivesGoesFirstThenTheAddedThenTheDetected() {
        val list = SourceList.of(
            added = listOf(strava, garmin, adidas),
            arrived = mapOf(adidas to ago(7200), RunSource.POLAR to ago(60)),
            seen = mapOf(RunSource.COROS to ago(9000), RunSource.SUUNTO to ago(100), garmin to ago(10)),
            uploaded = listOf(RunSource.XIAOMI, adidas),
        )
        assertEquals(listOf(RunSource.POLAR, adidas, strava, garmin, RunSource.SUUNTO, RunSource.COROS, RunSource.XIAOMI), list)
    }

    @Test fun onlyKnownPackagesAreDetected() {
        assertEquals(garmin, SourceList.detected(garminApp))
        assertEquals(adidas, SourceList.detected("com.runtastic.android"))
        assertNull(SourceList.detected("com.example.watch"))
        assertNull(SourceList.detected("com.stravaclone"))
        assertNull(SourceList.detected("com.google.android.apps.fitness"))   // says nothing about the watch
    }

    @Test fun oneThatDoesNotWorkHereIsNeverNextToOthers() {
        val apple = RunSource.APPLE
        assertEquals(listOf(garmin), SourceList.of(added = listOf(apple, garmin), focused = apple))
        assertEquals(listOf(apple), SourceList.of(added = listOf(apple), focused = apple))
        assertEquals(emptyList<RunSource>(), SourceList.of(added = emptyList(), focused = null))
        assertEquals(
            listOf(apple), SourceList.of(added = listOf(apple), focused = apple, platform = PathPlatform.IOS),
        )
    }

    @Test fun oneTakenOutComesBackOnlyWithANewerRun() {
        val removed = mapOf(garmin to ago(100))
        fun tree(arrived: Map<RunSource, Instant> = emptyMap(), seen: Map<RunSource, Instant> = emptyMap()) =
            SourceList.of(added = listOf(adidas), arrived = arrived, seen = seen, uploaded = listOf(garmin), removed = removed)
        assertEquals(listOf(adidas), tree())
        assertEquals(listOf(adidas), tree(arrived = mapOf(garmin to ago(200)), seen = mapOf(garmin to ago(300))))
        assertEquals(listOf(adidas, garmin), tree(seen = mapOf(garmin to ago(10))))
        assertEquals(listOf(garmin, adidas), tree(arrived = mapOf(garmin to ago(10))))
    }

    @Test fun anUnknownPackageProvesAWatchOnlyWhenItIsTheOnlyOne() {
        val unknown = "com.example.watch"
        assertTrue(SourceList.onlyWatch(listOf(garmin, adidas, strava)))
        assertTrue(garmin.counts(unknown, onlyWatch = true))
        val two = listOf(garmin, RunSource.OTHER)
        assertTrue(!SourceList.onlyWatch(two))
        for (watch in two) assertTrue(!watch.counts(unknown, onlyWatch = false))
        assertTrue(garmin.counts(garminApp, onlyWatch = false))
    }

    @Test fun anAppPickedInTheOldVersionWithoutItsStepStillAsksForIt() {
        val store = store(mutableMapOf(), mutableMapOf("watch_brand" to "ADIDAS"))
        store.migrate(connected = true, now = now)   // connected by the runs of a Garmin
        assertEquals(listOf(adidas), store.added)
        assertNull(store.claimedAt(adidas))
    }

    @Test fun theOldSingleSourceBecomesTheFirstAddedOne() {
        val kv = mutableMapOf<String, String?>("ran_at" to "1000", "ran_newest" to "500", "timeline" to "[[1,\"waiting\"]]")
        val store = store(kv, mutableMapOf("watch_brand" to "GARMIN"))
        store.migrate(connected = true, now = now)
        store.migrate(connected = false, now = ago(-60))
        assertEquals(listOf(garmin), store.added)
        assertEquals(garmin, store.source)
        assertEquals(now, store.claimedAt(garmin))   // it was connected: it opens as it was
        assertEquals(Instant.ofEpochMilli(1000), store.ranAt(garmin))
        assertEquals(Instant.ofEpochMilli(500), store.ranNewest(garmin))
        assertEquals("waiting", store.timeline(garmin).single().second)
        assertNull(kv["ran_at"])
        store.focus(RunSource.POLAR)   // only detected: looking at it does not add it
        assertEquals(listOf(garmin), store.added)
        store.add(adidas)
        store.add(adidas)
        assertEquals(listOf(garmin, adidas), store.added)
        store.remove(garmin, now)
        assertEquals(listOf(adidas), store.added)
        assertEquals(now, store.removedAt(garmin))
        store.remove(adidas, now)
        assertEquals(emptyList<RunSource>(), store.added)   // empty stays empty: the old choice does not come back
    }

    @Test fun signingOutAndInKeepsBothSourcesAndTheirRuns() {
        val store = store(mutableMapOf(), mutableMapOf())
        for (source in listOf(garmin, adidas)) {
            store.add(source)
            store.claim(source, ago(9000))
            store.setLlegada(source, llegada(source))
            store.ran(source, ago(60), ago(120))
            store.setReported(source, "x")
            store.setTimeline(source, listOf(now to "arrived"))
        }
        store.focus(adidas)
        store.remove(RunSource.POLAR, now)
        store.clearAccount()
        assertNull(store.removedAt(RunSource.POLAR))
        assertEquals(listOf(garmin, adidas), store.added)
        assertEquals(adidas, store.source)
        for (source in store.added) {
            assertNull(store.claimedAt(source))
            assertNull(store.llegada(source))
            assertNull(store.ranAt(source))
            assertNull(store.reported(source))
            assertTrue(store.timeline(source).isEmpty())
        }

        // Signed in again, permissions still there: the added ones are claimed and the server says what it had.
        for (source in store.added) store.claim(source, now)
        for (source in store.added) store.setLlegada(source, llegada(source))
        fun tree(connected: Boolean) = TreeView.of(
            store.added.map {
                PathView.of(
                    PhoneState(
                        source = it, now = now, installed = true, claimedAt = store.claimedAt(it), granted = Permissions.ALL,
                        connected = connected, connectedAt = now.takeIf { connected }, read = TestRead(), server = PathServer.OK,
                        llegada = store.llegada(it), serverAnswered = true,
                    ),
                )
            },
            store.source,
        )!!
        val before = tree(connected = false)
        assertTrue(before.paused)
        assertEquals(listOf("garmin:step2", "adidas:step2"), before.codes)
        assertEquals(setOf(SourceWord.PAUSED), before.look.words.values.toSet())
        assertEquals(LinkLook.OFF, before.look.trunk)
        val after = tree(connected = true)
        assertTrue(!after.paused)
        assertEquals(listOf("garmin:arrived", "adidas:arrived"), after.codes)
    }

    private fun llegada(source: RunSource) = Llegada(source.pkg!!, 5.0, 1800, ago(3600), true, null)

    private fun store(kv: MutableMap<String, String?>, choice: MutableMap<String, String?>) = PathStore(map(kv), map(choice))

    private fun map(m: MutableMap<String, String?>) = object : KeyValue {
        override fun get(key: String) = m[key]
        override fun set(key: String, value: String?) { m[key] = value }
    }
}
