package com.ahilallevas.app.sources

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Every row of apps/shared/connection_tree.json, the table Android and iOS share. */
class SourceTreeTest {
    private val table = JSONObject(File(System.getProperty("user.dir"), "../../shared/connection_tree.json").readText())

    @Test fun everyRowOfTheSharedTable() {
        val rows = table.getJSONArray("rows")
        val wrong = mutableListOf<String>()
        for (i in 0 until rows.length()) {
            val row = rows.getJSONObject(i)
            val sources = objects(row.getJSONArray("sources")).map { s ->
                TreeSource(
                    source(s.getString("source")),
                    PathCase.entries.single { it.id == s.getString("case") },
                    look(s.getString("first")), look(s.getString("second")),
                    if (s.isNull("minutes")) null else s.getLong("minutes"),
                )
            }
            val got = SourceTree.of(sources, if (row.isNull("focused")) null else source(row.getString("focused")))
            val words = row.getJSONObject("words")
            val expected = TreeLook(
                strings(row.getJSONArray("visible")).map(::source), row.getInt("more"), row.getBoolean("hidden_pending"),
                look(row.getString("trunk")),
                words.keys().asSequence().associate { source(it) to SourceWord.valueOf(words.getString(it).uppercase()) },
            )
            if (got != expected) wrong += "${row.getString("name")}: expected $expected, got $got"
        }
        assertEquals("", wrong.joinToString("\n"))
    }

    private fun source(id: String) = RunSource.entries.single { it.id == id }
    private fun look(name: String) = LinkLook.valueOf(name.uppercase())
    private fun objects(a: JSONArray) = List(a.length()) { a.getJSONObject(it) }
    private fun strings(a: JSONArray) = List(a.length()) { a.getString(it) }
}
