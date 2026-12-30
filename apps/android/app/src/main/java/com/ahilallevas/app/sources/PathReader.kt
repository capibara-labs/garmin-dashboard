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
        return PathStore(PrefsKeyValue(c, "connect_path"), PrefsKeyValue(c, "sources.ConnectActivity"))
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

    suspend fun testRead(context: Context, granted: Set<String>, source: RunSource?): TestRead? =
        if (health(context) != PathHealth.OK) {
            null
        } else {
            TestRead.run(HealthConnectSource(context.applicationContext), granted, Instant.now(), ZoneId.systemDefault(), source)
        }

    /**
     * [answer] = what the last test of the connection said; [serverAnswered] = the report got an answer, so the stored
     * arrival is current.
     */
    fun state(context: Context, granted: Set<String>, read: TestRead?, answer: ServerAnswer?, serverAnswered: Boolean): PhoneState {
        val sync = PrefsSyncStore(context.applicationContext)
        val path = store(context)
        val source = path.source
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
            ranAt = path.ranAt,
            ranNewest = path.ranNewest,
        )
    }
}

class PrefsKeyValue(context: Context, name: String) : KeyValue {
    private val prefs = context.getSharedPreferences(name, Context.MODE_PRIVATE)
    override fun get(key: String): String? = prefs.getString(key, null)
    override fun set(key: String, value: String?) = prefs.edit().apply { if (value == null) remove(key) else putString(key, value) }.apply()
}
