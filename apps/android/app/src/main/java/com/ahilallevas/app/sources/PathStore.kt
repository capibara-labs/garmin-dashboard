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
    var source: RunSource?
        get() = RunSource.of(choice.get(CHOICE_KEY))
        set(v) = choice.set(CHOICE_KEY, v?.name)

    fun claimedAt(source: RunSource): Instant? = instant("claimed_${source.id}")
    fun claim(source: RunSource, at: Instant) = putInstant("claimed_${source.id}", at)

    /** When the person said «I ran and it does not show», and the end of the newest run known then. */
    val ranAt: Instant? get() = instant("ran_at")
    val ranNewest: Instant? get() = instant("ran_newest")

    fun ran(at: Instant, newestKnown: Instant?) {
        putInstant("ran_at", at)
        putInstant("ran_newest", newestKnown)
    }

    /** The permission dialog was answered without the workouts permission. */
    var refused: Boolean
        get() = kv.get("refused") != null
        set(v) = kv.set("refused", if (v) "1" else null)

    fun llegada(source: RunSource): Llegada? = kv.get("llegada_${source.id}")?.let { parsed(it) { s -> Llegada.parse(JSONObject(s)) } }
    fun setLlegada(source: RunSource, value: Llegada?) = kv.set("llegada_${source.id}", value?.json()?.toString())

    /** The cases this phone went through, oldest first. */
    var timeline: List<Pair<Instant, String>>
        get() = kv.get("timeline")?.let { s ->
            parsed(s) { text ->
                val a = JSONArray(text)
                List(a.length()) { i -> a.getJSONArray(i).let { Instant.ofEpochSecond(it.getLong(0)) to it.getString(1) } }
            }
        } ?: emptyList()
        set(v) = kv.set("timeline", JSONArray(v.takeLast(TIMELINE).map { JSONArray().put(it.first.epochSecond).put(it.second) }).toString())

    /** Source, case and looks of the last report: a new one is a change. */
    var reported: String?
        get() = kv.get("reported")
        set(v) = kv.set("reported", v)

    var dailyAt: Instant?
        get() = instant("daily_at")
        set(v) = putInstant("daily_at", v)

    /** Reports that could not be sent, oldest first. */
    var queue: List<String>
        get() = kv.get("queue")?.let { s -> parsed(s) { text -> JSONArray(text).let { a -> List(a.length()) { a.getString(it) } } } }
            ?: emptyList()
        set(v) = kv.set("queue", if (v.isEmpty()) null else JSONArray(v.takeLast(QUEUE)).toString())

    /** Sign out: nothing of this account may reach the next one. The choice stays, to connect it again. */
    fun clearAccount() {
        for (s in RunSource.entries) {
            kv.set("claimed_${s.id}", null)
            kv.set("llegada_${s.id}", null)
        }
        for (key in listOf("ran_at", "ran_newest", "refused", "timeline", "reported", "daily_at", "queue")) kv.set(key, null)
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
        const val QUEUE = 20
        const val TIMELINE = 10
    }
}
