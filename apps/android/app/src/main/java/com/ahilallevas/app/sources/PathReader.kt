package com.ahilallevas.app.sources

import android.content.Context
import kotlinx.coroutines.CancellationException
import java.time.Instant
import java.time.ZoneId

/** Reads this phone into a [PhoneState]. Nothing here throws: a read that fails says nothing. */
object PathReader {
    fun store(context: Context): PathStore {
        val c = context.applicationContext
        // The second file is the activity's own preferences, where the picked watch has always been.
        val store = PathStore(PrefsKeyValue(c, "connect_path"), PrefsKeyValue(c, "sources.ConnectActivity"))
        store.migrate(PrefsSyncStore(c).connected, Instant.now())
        return store
    }

    fun health(context: Context): PathHealth = when (HcAvailability.of(Sources.status(context))) {
        HcAvailability.AVAILABLE -> PathHealth.OK
        HcAvailability.UPDATE_REQUIRED -> PathHealth.MISSING
        HcAvailability.UNAVAILABLE -> PathHealth.UNSUPPORTED
    }

    fun installed(context: Context, source: RunSource?): Boolean? =
        source?.pkg?.let { context.packageManager.getLaunchIntentForPackage(it) != null }

    suspend fun granted(context: Context): Set<String> = try {
        if (health(context) == PathHealth.OK) HealthConnectSource(context.applicationContext).granted() else emptySet()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        emptySet()
    }

    suspend fun testRead(context: Context, granted: Set<String>, sources: Collection<RunSource>): TestRead? =
        if (health(context) != PathHealth.OK) {
            null
        } else {
            TestRead.run(HealthConnectSource(context.applicationContext), granted, Instant.now(), ZoneId.systemDefault(), sources)
        }

    /**
     * What the phone holds of each source of the tree, all from the same [read]. [answer] = what the last test of the
     * connection said; [answered] = the report got an answer about that source, so its stored arrival is current.
     * [alone] = a source that does not work on this phone and was just picked: it is shown by itself.
     */
    fun states(
        context: Context, granted: Set<String>, read: TestRead?, answer: ServerAnswer?,
        answered: (RunSource) -> Boolean = { false }, alone: RunSource? = null,
    ): List<PhoneState> {
        val sync = PrefsSyncStore(context.applicationContext)
        val path = store(context)
        val arrived = RunSource.entries.mapNotNull { s -> path.llegada(s)?.let { s to it.endedAt } }.toMap()
        val seen = mutableMapOf<RunSource, Instant>()
        for ((origin, run) in read?.runs.orEmpty()) {
            val source = SourceList.detected(origin) ?: continue
            seen[source] = maxOf(seen[source] ?: run.end, run.end)
        }
        val uploaded = sync.runOrigins.mapNotNull { SourceList.detected(it) }
        val removed = RunSource.entries.mapNotNull { s -> path.removedAt(s)?.let { s to it } }.toMap()
        val list = if (alone != null) listOf(alone)
        else SourceList.of(path.added, arrived, seen, uploaded, path.source, removed = removed)
        return list.map { state(context, it, SourceList.onlyWatch(list), granted, read, answer, answered(it)) }
    }

    /** One source; null = nothing found or picked yet: the screen that connects Health, or asks what you run with. */
    fun state(
        context: Context, source: RunSource?, onlyWatch: Boolean, granted: Set<String>, read: TestRead?, answer: ServerAnswer?,
        serverAnswered: Boolean,
    ): PhoneState {
        val sync = PrefsSyncStore(context.applicationContext)
        val path = store(context)
        return PhoneState(
            source = source,
            now = Instant.now(),
            health = health(context),
            installed = installed(context, source),
            claimedAt = source?.let { path.claimedAt(it) },
            granted = granted,
            refused = path.refused,
            connected = sync.connected,
            connectedAt = sync.connectedAt,
            read = read,
            server = PathGatherer.server(answer, sync.lastError),
            llegada = source?.let { path.llegada(it) },
            serverAnswered = serverAnswered,
            runOrigins = sync.runOrigins,
            lastSuccess = sync.lastSuccess,
            ranAt = source?.let { path.ranAt(it) },
            ranNewest = source?.let { path.ranNewest(it) },
            onlyWatch = onlyWatch,
        )
    }
}

class PrefsKeyValue(context: Context, name: String) : KeyValue {
    private val prefs = context.getSharedPreferences(name, Context.MODE_PRIVATE)
    override fun get(key: String): String? = prefs.getString(key, null)
    override fun set(key: String, value: String?) = prefs.edit().apply { if (value == null) remove(key) else putString(key, value) }.apply()
}
