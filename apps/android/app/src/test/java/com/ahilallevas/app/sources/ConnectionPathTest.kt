package com.ahilallevas.app.sources

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Every row of apps/shared/connection_cases.json, the table Android, iOS and the web share. */
class ConnectionPathTest {
    /** The test JVM runs in apps/android/app, so the shared folder is two levels up. */
    private val table = JSONObject(File(System.getProperty("user.dir"), "../../shared/connection_cases.json").readText())

    @Test fun everyRowOfTheSharedTable() {
        assertEquals(ConnectionPath.LATE_MINUTES, table.getLong("late_minutes"))
        val defaults = table.getJSONObject("defaults")
        val rows = table.getJSONArray("rows")
        val wrong = mutableListOf<String>()
        for (i in 0 until rows.length()) {
            val row = rows.getJSONObject(i)
            val facts = JSONObject(defaults.toString())
            val own = row.getJSONObject("facts")
            for (key in own.keys()) facts.put(key, own.get(key))
            val got = ConnectionPath.of(factsOf(facts))
            val actual = listOf(got.case.id, got.first.name.lowercase(), got.second.name.lowercase(), got.action.name.lowercase())
            val expected = listOf("case", "first", "second", "action").map { row.getString(it) }
            if (actual != expected) wrong += "${row.getString("name")}: expected $expected, got $actual"
        }
        assertEquals("", wrong.joinToString("\n"))
    }

    @Test fun theTableCoversEveryCase() {
        val rows = table.getJSONArray("rows")
        val seen = (0 until rows.length()).map { rows.getJSONObject(it).getString("case") }.toSet()
        assertEquals(PathCase.entries.map { it.id }.toSet(), seen)
    }

    private fun factsOf(j: JSONObject) = PathFacts(
        platform = PathPlatform.valueOf(j.getString("platform").uppercase()),
        source = text(j, "source")?.let { id -> RunSource.entries.single { it.id == id } },
        health = PathHealth.valueOf(j.getString("health").uppercase()),
        installed = flag(j, "installed"),
        claimed = j.getBoolean("claimed"),
        permission = PathPermission.valueOf(j.getString("permission").uppercase()),
        background = flag(j, "background"),
        connected = j.getBoolean("connected"),
        read = j.getBoolean("read"),
        own = j.optJSONObject("own")?.let { OwnRun(it.getBoolean("after_connect"), it.getBoolean("no_distance"), it.getLong("minutes")) },
        others = j.getBoolean("others"),
        distanceOnly = j.getBoolean("distance_only"),
        server = text(j, "server")?.let { PathServer.valueOf(it.uppercase()) },
        arrived = j.optJSONObject("arrived")?.let {
            Arrived(it.getBoolean("counts"), it.optBoolean("older"), if (it.has("minutes")) it.getLong("minutes") else null)
        },
        ran = j.getBoolean("ran"),
    )

    private fun text(j: JSONObject, key: String): String? = if (j.isNull(key)) null else j.getString(key)

    private fun flag(j: JSONObject, key: String): Boolean? = if (j.isNull(key)) null else j.getBoolean(key)
}
