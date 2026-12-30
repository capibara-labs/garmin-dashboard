package com.ahilallevas.app.sources

import com.ahilallevas.app.ApiApp
import com.ahilallevas.app.RespuestaHttp
import com.ahilallevas.app.Transporte
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class ConnectionReportTest {
    private val now = Instant.parse("2026-12-30T15:00:00Z")

    private val state = PhoneState(
        source = RunSource.STRAVA, now = now, installed = true, claimedAt = now.minusSeconds(600), granted = Permissions.ALL,
        connected = true, connectedAt = now.minusSeconds(3600),
        read = TestRead(workouts = 1, apps = listOf("com.strava"), runs = mapOf("com.strava" to RunSeen(now.minusSeconds(300), false))),
    )

    private fun body(reason: ReportReason = ReportReason.CHANGE) = ReportBody.build(
        ReportDevice("1.1.0", "Android 15", 35, "Google", "Pixel 9"), state, ConnectionPath.of(PathGatherer.facts(state)), reason,
        listOf(now.minusSeconds(90) to "waiting"), "http_400_bad thing", listOf("strava:on_the_way", "garmin:arrived"),
    )

    @Test fun theBodyHasTheShapeOfThePlanAndNothingPersonal() {
        val j = body()
        assertEquals(setOf("plataforma", "elegida", "caso", "primero", "segundo", "motivo", "datos", "linea"), j.keys().asSequence().toSet())
        assertEquals("strava", j.getString("elegida"))
        assertEquals("on_the_way", j.getString("caso"))
        assertEquals("cambio", j.getString("motivo"))
        assertEquals("[[90,\"waiting\"]]", j.getJSONArray("linea").toString())
        val data = j.getJSONObject("datos")
        assertEquals(5, data.getJSONObject("nueva").getInt("hace_min"))
        assertEquals("http_400_bad_thing", data.getString("ultimo_error"))
        assertEquals("[\"strava:on_the_way\",\"garmin:arrived\"]", data.getJSONArray("arbol").toString())
        val text = j.toString()
        for (word in listOf("km", "distancia_m", "fc", "bpm", "2026-12", "correo")) assertFalse(word, text.contains("\"$word\""))
        assertFalse(text.contains("2026-12-30"))
        assertTrue(text.length < 8 * 1024)
    }

    @Test fun theRequestAndTheAnswer() {
        var sent: Triple<String, String, Map<String, String>>? = null
        var answer = RespuestaHttp(200, """{"ok":true,"llegada":{"app":"com.strava","km":5.04,"duracion_s":2476,"hace_min":3,"cuenta":false,"motivo":"ritmo"}}""")
        val transport = object : Transporte {
            override fun enviar(metodo: String, url: String, cuerpo: String?) = answer
            override fun enviar(metodo: String, url: String, cuerpo: String?, cabeceras: Map<String, String>): RespuestaHttp {
                sent = Triple(metodo, url, cabeceras)
                return answer
            }
        }
        val api = ApiApp("https://example.test/", transport) { null }
        val reply = api.reportConnection(body(), "key1", now)
        assertEquals(ReportReply.Sent(Llegada("com.strava", 5.04, 2476, now.minusSeconds(180), false, "ritmo")), reply)
        assertEquals("POST", sent?.first)
        assertEquals("https://example.test/api/app/conexion/estado", sent?.second)
        assertEquals("key1", sent?.third?.get("X-Ahi-Conexion"))
        answer = RespuestaHttp(200, """{"ok":true,"llegada":null}""")
        assertEquals(ReportReply.Sent(null), api.reportConnection(body(), null, now))
        assertTrue(sent!!.third.isEmpty())
        answer = RespuestaHttp(200, """{"ok":true,"llegada":null,"fuentes":[{"fuente":"garmin","app":"com.garmin.x","km":8.2,
            "duracion_s":3000,"hace_min":10,"cuenta":true,"motivo":null},{"fuente":"fitbit","app":"com.fitbit"}]}""")
        val garmin = Llegada("com.garmin.x", 8.2, 3000, now.minusSeconds(600), true, null)
        assertEquals(ReportReply.Sent(null, mapOf(RunSource.GARMIN to garmin)), api.reportConnection(body(), null, now))
        for ((code, expected) in listOf(
            404 to ReportReply.Refused, 422 to ReportReply.Refused, 401 to ReportReply.NoSession,
            429 to ReportReply.Unreachable, 500 to ReportReply.Unreachable,
        )) {
            answer = RespuestaHttp(code, "")
            assertEquals("$code", expected, api.reportConnection(body(), null, now))
        }
    }

    private fun store(): PathStore {
        val map = mutableMapOf<String, String?>()
        val kv = object : KeyValue {
            override fun get(key: String) = map[key]
            override fun set(key: String, value: String?) { map[key] = value }
        }
        return PathStore(kv, kv)
    }

    @Test fun changesWaitForTheConnectionAndGoInOrderWithTheirAge() {
        val store = store()
        var online = false
        val posted = mutableListOf<JSONObject>()
        var clock = now
        val sender = ReportSender(store, { if (online) { posted += it; ReportReply.Sent(null) } else ReportReply.Unreachable }, { clock })
        repeat(25) { sender.send(body(), keep = true) }
        sender.send(body(ReportReason.OPEN), keep = false)
        assertEquals(20, store.queue.size)
        online = true
        clock = now.plusSeconds(100)
        assertEquals(ReportReply.Sent(null), sender.send(body(ReportReason.TEST), keep = true))
        assertEquals(21, posted.size)
        assertEquals("prueba", posted.last().getString("motivo"))
        assertEquals(190, posted.first().getJSONArray("linea").getJSONArray(0).getInt(0))
        assertTrue(store.queue.isEmpty())
    }

    @Test fun anOlderServerIsSilentAndASignOutDropsTheQueue() {
        val store = store()
        ReportSender(store, { ReportReply.Refused }).send(body(), keep = true)
        assertTrue(store.queue.isEmpty())
        ReportSender(store, { ReportReply.Unreachable }).send(body(), keep = true)
        store.clearAccount()
        assertTrue(store.queue.isEmpty())
        val reply = ReportSender(store, { ReportSender.generation++; ReportReply.Unreachable }).send(body(), keep = true)
        assertEquals(ReportReply.Refused, reply)
        assertTrue(store.queue.isEmpty())
        assertNull(store.llegada(RunSource.STRAVA))
    }
}
