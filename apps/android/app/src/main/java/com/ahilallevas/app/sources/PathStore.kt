package com.ahilallevas.app.sources

import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant

/** Strings by name: SharedPreferences on the phone, a map in the tests. */
interface KeyValue {
    fun get(key: String): String?
    fun set(key: String, value: String?)
}

/** The newest run or walk of the chosen app the server has (`llegada` of the report answer). */
data class Llegada(val app: String, val km: Double, val durationS: Long, val endedAt: Instant, val counts: Boolean, val reason: String?) {
    fun json(): JSONObject = JSONObject().put("app", app).put("km", km).put("duration_s", durationS)
        .put("ended_at", endedAt.epochSecond).put("counts", counts).put("reason", reason ?: JSONObject.NULL)

    companion object {
        fun parse(j: JSONObject) = Llegada(
            j.optString("app"), j.optDouble("km", 0.0), j.optLong("duration_s"), Instant.ofEpochSecond(j.optLong("ended_at")),
            j.optBoolean("counts", true), if (j.isNull("reason")) null else j.optString("reason"),
        )
    }
}

/**
 * What the «connect» path remembers. [choice] holds what the person runs with: the preferences file the screen has always
 * used, so the watch picked in an older version is still there. Everything in [kv] belongs to the signed-in account.
 */
class PathStore(private val kv: KeyValue, private val choice: KeyValue) {
    /** The source the screen is showing. */
    var source: RunSource?
        get() = RunSource.of(choice.get(CHOICE_KEY))
        set(v) = choice.set(CHOICE_KEY, v?.name)

    /** The sources added by hand, oldest first. Like the choice, they stay when signing out. */
    val added: List<RunSource>
        get() = choice.get(ADDED_KEY)?.split(',')?.mapNotNull { RunSource.of(it) } ?: listOfNotNull(source)

    /**
     * An older version kept one source: it becomes the first one added, with what was remembered about it. When it was
     * [connected] the step of a watch counts as done, so it opens as it was. Does nothing the second time.
     */
    fun migrate(connected: Boolean, now: Instant) {
        if (choice.get(ADDED_KEY) != null) return
        val old = source
        save(listOfNotNull(old))
        if (old == null) return
        for (key in PER_SOURCE_SINCE_ONE) {
            kv.get(key)?.let { kv.set("${key}_${old.id}", it) }
            kv.set(key, null)
        }
        // A phone app may have been picked without ever doing its step: the runs of another one kept the phone connected.
        if (connected && old.isWatch && claimedAt(old) == null) claim(old, now)
    }

    fun add(source: RunSource) {
        kv.set("removed_${source.id}", null)
        if (source !in added) save(added + source)
    }

    /** Takes it out of the tree; [removedAt] keeps it out until something newer is seen. */
    fun remove(source: RunSource, at: Instant) {
        putInstant("removed_${source.id}", at)
        save(added - source)
    }

    fun removedAt(source: RunSource): Instant? = instant("removed_${source.id}")

    /** Keeps the list from before the focus moves, so an old choice is not lost. */
    fun focus(source: RunSource) {
        save(added)
        this.source = source
    }

    private fun save(list: List<RunSource>) = choice.set(ADDED_KEY, list.joinToString(",") { it.name })

    fun claimedAt(source: RunSource): Instant? = instant("claimed_${source.id}")
    fun claim(source: RunSource, at: Instant) = putInstant("claimed_${source.id}", at)

    /** When the person said «I ran and it does not show», and the end of the newest run known then. */
    fun ranAt(source: RunSource): Instant? = instant("ran_at_${source.id}")
    fun ranNewest(source: RunSource): Instant? = instant("ran_newest_${source.id}")

    fun ran(source: RunSource, at: Instant, newestKnown: Instant?) {
        putInstant("ran_at_${source.id}", at)
        putInstant("ran_newest_${source.id}", newestKnown)
    }

    /** The permission dialog was answered without the workouts permission. */
    var refused: Boolean
        get() = kv.get("refused") != null
        set(v) = kv.set("refused", if (v) "1" else null)

    fun llegada(source: RunSource): Llegada? = kv.get("llegada_${source.id}")?.let { parsed(it) { s -> Llegada.parse(JSONObject(s)) } }
    fun setLlegada(source: RunSource, value: Llegada?) = kv.set("llegada_${source.id}", value?.json()?.toString())

    /** The cases this source went through on this phone, oldest first. */
    fun timeline(source: RunSource): List<Pair<Instant, String>> = kv.get("timeline_${source.id}")?.let { s ->
        parsed(s) { text ->
            val a = JSONArray(text)
            List(a.length()) { i -> a.getJSONArray(i).let { Instant.ofEpochSecond(it.getLong(0)) to it.getString(1) } }
        }
    } ?: emptyList()

    fun setTimeline(source: RunSource, value: List<Pair<Instant, String>>) = kv.set(
        "timeline_${source.id}", JSONArray(value.takeLast(TIMELINE).map { JSONArray().put(it.first.epochSecond).put(it.second) }).toString(),
    )

    /** Source, case and looks of its last report: a new one is a change. */
    fun reported(source: RunSource): String? = kv.get("reported_${source.id}")
    fun setReported(source: RunSource, value: String) = kv.set("reported_${source.id}", value)

    var dailyAt: Instant?
        get() = instant("daily_at")
        set(v) = putInstant("daily_at", v)

    /** Reports that could not be sent, oldest first. */
    var queue: List<String>
        get() = kv.get("queue")?.let { s -> parsed(s) { text -> JSONArray(text).let { a -> List(a.length()) { a.getString(it) } } } }
            ?: emptyList()
        set(v) = kv.set("queue", if (v.isEmpty()) null else JSONArray(v.takeLast(QUEUE)).toString())

    /** Sign out: nothing of this account may reach the next one. The choice and the added ones stay, to connect them again. */
    fun clearAccount() {
        for (s in RunSource.entries) {
            for (key in listOf("claimed", "llegada", "ran_at", "ran_newest", "timeline", "reported", "removed")) kv.set("${key}_${s.id}", null)
        }
        for (key in PER_SOURCE_SINCE_ONE + listOf("refused", "reported", "daily_at", "queue")) kv.set(key, null)
    }

    private fun <T> parsed(text: String, read: (String) -> T): T? = try {
        read(text)
    } catch (e: org.json.JSONException) {
        null
    }

    private fun instant(key: String): Instant? = kv.get(key)?.toLongOrNull()?.let { Instant.ofEpochMilli(it) }
    private fun putInstant(key: String, v: Instant?) = kv.set(key, v?.toEpochMilli()?.toString())

    companion object {
        const val CHOICE_KEY = "watch_brand"
        const val ADDED_KEY = "sources"

        /** What an older version kept for its one source, under these names. */
        private val PER_SOURCE_SINCE_ONE = listOf("ran_at", "ran_newest", "timeline")
        const val QUEUE = 20
        const val TIMELINE = 10
    }
}
