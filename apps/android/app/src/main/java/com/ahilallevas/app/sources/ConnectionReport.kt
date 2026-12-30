package com.ahilallevas.app.sources

import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant

/*
 * The report of where the path stands (`POST /api/app/conexion/estado`, docs/PLAN_CONECTAR.md section 6), so a failure can
 * be debugged without asking the person. Never distance, exact time, route, heart rate, activity names or e-mail.
 */

/** Why it is sent. */
enum class ReportReason(val wire: String) { CHANGE("cambio"), RAN("corri"), TEST("prueba"), OPEN("abrir") }

sealed class ReportReply {
    /** [fuentes] = what the server has of every source; null = an older server, which says nothing about the others. */
    data class Sent(val llegada: Llegada?, val fuentes: Map<RunSource, Llegada>? = null) : ReportReply()
    /** Network or server: try again later. */
    object Unreachable : ReportReply()
    /** The session is not accepted: keep it for when there is one. */
    object NoSession : ReportReply()
    /** An older server, or a body it will not take: forget it, silently. */
    object Refused : ReportReply()
}

data class ReportDevice(val app: String, val system: String, val sdk: Int, val brand: String, val model: String)

object ReportBody {
    const val MAX_TREE = 15

    fun build(
        device: ReportDevice,
        state: PhoneState,
        path: ConnectionPath,
        reason: ReportReason,
        timeline: List<Pair<Instant, String>>,
        lastError: String?,
        /** One «source:case» per source of the tree. */
        tree: List<String> = emptyList(),
    ): JSONObject {
        val facts = PathGatherer.facts(state)
        fun minutesAgo(t: Instant) = maxOf(0, Duration.between(t, state.now).toMinutes())
        val data = JSONObject()
            .put("app", device.app).put("sistema", device.system.take(80)).put("android", device.sdk)
            .put("marca", device.brand.take(80)).put("modelo", device.model.take(80))
            .put("health", state.health.name.lowercase())
            .put("permisos", JSONArray(Diagnostics.permissions(state.granted)))
            .put("segundo_plano", Permissions.BACKGROUND in state.granted)
            .put("conectada", state.connected)
        state.installed?.let { data.put("instalada", it) }
        state.claimedAt?.let { data.put("dijo_listo_hace_min", minutesAgo(it)) }
        state.connectedAt?.let { data.put("conectada_hace_min", minutesAgo(it)) }
        state.lastSuccess?.let { data.put("ultimo_ok_hace_min", minutesAgo(it)) }
        lastError?.let { data.put("ultimo_error", it.replace(' ', '_').take(80)) }
        state.server?.let { data.put("servidor", it.name.lowercase()) }
        state.read?.let { read ->
            data.put(
                "lectura",
                JSONObject().put("entrenos", read.workouts).put("apps", JSONArray(read.apps.take(10).map { it.take(100) }))
                    .put("solo_distancia", state.source?.pkg in read.distanceOnly),
            )
            read.failure?.let { data.put("excepcion", it.take(80)) }
        }
        facts.own?.let {
            data.put("nueva", JSONObject().put("hace_min", it.minutes).put("sin_distancia", it.noDistance).put("despues_de_conectar", it.afterConnect))
        }
        if (tree.isNotEmpty()) data.put("arbol", JSONArray(tree.take(MAX_TREE)))
        val history = JSONArray()
        for ((at, case) in timeline) history.put(JSONArray().put(maxOf(0, Duration.between(at, state.now).seconds)).put(case))
        return JSONObject()
            .put("plataforma", "android")
            .put("elegida", state.source?.id ?: JSONObject.NULL)
            .put("caso", path.case.id)
            .put("primero", path.first.name.lowercase())
            .put("segundo", path.second.name.lowercase())
            .put("motivo", reason.wire)
            .put("datos", data)
            .put("linea", history)
    }
}

/** Sends a report after the ones that are waiting; [keep] puts it in the queue when the server cannot be reached. */
class ReportSender(
    private val store: PathStore,
    private val post: (JSONObject) -> ReportReply,
    private val now: () -> Instant = { Instant.now() },
) {
    /** Sends what is waiting, oldest first. False = something is still there. */
    fun flush(): Boolean {
        val account = generation
        while (true) {
            val item = store.queue.firstOrNull() ?: return true
            val body = parse(item)
            val reply = if (body == null) ReportReply.Refused else post(body)
            if (account != generation) return true   // signed out meanwhile: nothing of the old account is touched
            if (reply == ReportReply.Unreachable || reply == ReportReply.NoSession) return false
            store.queue = store.queue.drop(1)
        }
    }

    fun send(body: JSONObject, keep: Boolean): ReportReply {
        val account = generation
        val reply = if (flush()) post(body) else ReportReply.Unreachable
        if (account != generation) return ReportReply.Refused
        if (keep && (reply == ReportReply.Unreachable || reply == ReportReply.NoSession)) {
            store.queue = store.queue + JSONObject().put("at", now().epochSecond).put("body", body).toString()
        }
        return reply
    }

    /** The history says «seconds ago»: a report that waited is that much older. */
    private fun parse(item: String): JSONObject? = try {
        val j = JSONObject(item)
        val body = j.getJSONObject("body")
        val waited = maxOf(0, now().epochSecond - j.getLong("at"))
        body.optJSONArray("linea")?.let { history ->
            for (i in 0 until history.length()) history.getJSONArray(i).let { it.put(0, it.getLong(0) + waited) }
        }
        body
    } catch (e: org.json.JSONException) {
        null
    }

    companion object {
        /** Grows at every sign out. */
        @Volatile var generation = 0
    }
}
