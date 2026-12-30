package com.ahilallevas.app.sources

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.TemaApp
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

/**
 * Debug only: the connect screen with made-up facts, to look at it without a watch or a server.
 * `adb shell am start -S -n com.ahilallevas.app/.sources.PathGalleryActivity --es case add_adidas --es theme dark`
 * Cases: `question`, `question_more`, `list`, `connect_health`, `searching`, `nothing_found`, a situation of the tree
 * ([TREES]) or the id of a [PathCase] (one source). `--ez offer true` = the first start.
 * Tapping a source chooses it. Language and font size are the system's.
 */
class PathGalleryActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.aplicar(this, intent.getStringExtra("theme") ?: "light")
        TemaApp.barras(this)
        val name = intent.getStringExtra("case") ?: "question"
        val offer = intent.getBooleanExtra("offer", false)
        // Before anything is known: connect first, then look.
        val unknown = when (name) {
            "connect_health" -> PathView.of(nothing(connected = false))
            "searching" -> PathView.of(nothing(connected = true).copy(read = null))
            else -> null
        }
        val one = PathCase.entries.find { it.id == name && it !in setOf(PathCase.CHOOSE, PathCase.CONNECT_HEALTH) }
        val spec = TREES[name] ?: TREES.getValue("three").takeIf { name == "list" || name == "question_more" }
        val views = spec?.sources?.map { (source, case) -> PathView.of(state(source, case)) }
            ?: one?.let { listOf(PathView.of(state(if (it == PathCase.INCOMPATIBLE) RunSource.APPLE else RunSource.STRAVA, it))) }
        check(one == null || views?.single()?.path?.case == one) { "$name gives ${views?.single()?.path?.case?.id}" }
        setContent {
            BarrasDelTema(this)
            var focused by remember { mutableStateOf(spec?.focused) }
            ConnectPage(rememberScrollState()) {
                val tree = views?.let { TreeView.of(it, focused) }
                when {
                    unknown != null -> {
                        EmptyScreen(unknown) {}
                        if (offer) OnlyUsLink {}
                    }
                    tree == null || name == "question_more" ->
                        PathQuestion(
                            present = tree?.views?.map { it.source }.orEmpty(), pick = {},
                            back = if (tree == null) null else ({}), alone = {},
                        )
                    name == "list" -> SourceListScreen(tree, choose = {}, back = {})
                    else -> PathBody(
                        tree, found = name == "found", offer, more = false, onMore = {}, close = {},
                        actions = PathActions(choose = { focused = it }, list = {}, add = {}, main = {}, ran = {}, openApp = {}),
                    ) {}
                }
            }
        }
    }

    private fun nothing(connected: Boolean) = PhoneState(
        source = null, now = Instant.now(), granted = if (connected) Permissions.ALL else emptySet(), connected = connected,
        read = TestRead(), server = PathServer.OK.takeIf { connected },
    )

    private class Spec(val focused: RunSource, val sources: List<Pair<RunSource, PathCase>>)

    /** What the phone would hold of [source] to be in [case]. */
    private fun state(source: RunSource, case: PathCase): PhoneState {
        val now = Instant.now()
        val morning = LocalDate.now().atTime(LocalTime.of(7, 30)).atZone(ZoneId.systemDefault()).toInstant()
        val end = if (morning.isBefore(now)) morning else now.minusSeconds(300)
        val origin = source.pkg ?: "com.example.watch"
        val meters = mapOf(RunSource.GARMIN to 8200.0, RunSource.STRAVA to 6100.0, RunSource.SAMSUNG to 3000.0, RunSource.PIXEL to 4500.0)[source]
            ?: 5040.0
        val connected = PhoneState(
            source = source, now = end.plusSeconds(300), installed = true, claimedAt = end.minusSeconds(3600), granted = Permissions.ALL,
            connected = true, connectedAt = end.minusSeconds(3600), read = TestRead(), server = PathServer.OK, onlyWatch = false,
        )
        fun run(found: Double? = meters) =
            TestRead(workouts = 1, apps = listOf(origin), runs = mapOf(origin to RunSeen(end, found == null, found, 2476)))
        val withRun = connected.copy(read = run())
        fun there(counts: Boolean = true, at: Instant = end) =
            Llegada(origin, meters / 1000, 2476, at, counts, if (counts) null else "ritmo")
        val arrived = withRun.copy(llegada = there())
        val longAgo = end.minusSeconds(95 * 86_400)
        return when (case) {
            PathCase.OLD -> connected.copy(llegada = there(at = longAgo))
            PathCase.CHOOSE, PathCase.CONNECT_HEALTH, PathCase.INCOMPATIBLE -> connected.copy(connected = false, granted = emptySet(), claimedAt = null)
            PathCase.HEALTH_UNSUPPORTED -> connected.copy(health = PathHealth.UNSUPPORTED, connected = false)
            PathCase.HEALTH_MISSING -> connected.copy(health = PathHealth.MISSING, connected = false)
            PathCase.APP_MISSING -> connected.copy(installed = false)
            PathCase.STEP1 -> connected.copy(claimedAt = null)
            PathCase.STEP2 -> connected.copy(connected = false, llegada = there())
            PathCase.CONNECT_FAILED -> connected.copy(connected = false, server = PathServer.OFFLINE)
            PathCase.PERMISSION_DENIED -> connected.copy(granted = Permissions.ALL - Kind.SESSION.permission)
            PathCase.PERMISSION_DISTANCE -> connected.copy(granted = Permissions.ALL - Kind.DISTANCE.permission)
            PathCase.ACCOUNT -> connected.copy(server = PathServer.REJECTED)
            PathCase.CHECKING -> connected.copy(read = null)
            PathCase.RUN_WITHOUT_DISTANCE -> connected.copy(read = run(null))
            PathCase.ON_THE_WAY -> withRun
            PathCase.STUCK_OFFLINE -> withRun.copy(server = PathServer.OFFLINE)
            PathCase.STUCK_SERVER -> withRun.copy(server = PathServer.DOWN)
            PathCase.STUCK_UNKNOWN -> withRun.copy(now = end.plusSeconds(7200))
            PathCase.ARRIVED -> arrived
            PathCase.ARRIVED_NOT_COUNTED -> withRun.copy(llegada = there(false))
            PathCase.BACKGROUND_OFF -> arrived.copy(granted = Permissions.ALL - Permissions.BACKGROUND)
            PathCase.READY -> withRun.copy(connectedAt = end.plusSeconds(60))
            PathCase.DISTANCE_ONLY -> connected.copy(read = TestRead(distanceOnly = setOf(origin)))
            PathCase.RAN_NOT_SEEN -> connected.copy(ranAt = end)
            PathCase.WAITING, PathCase.WAITING_UNCONFIRMED -> connected
        }
    }

    private companion object {
        val OK = PathCase.ARRIVED

        /** The situations of the sample (docs/muestras/conectar/arbol.html), and signed in again. */
        val TREES: Map<String, Spec> = run {
            val garmin = RunSource.GARMIN
            val adidas = RunSource.ADIDAS
            val strava = RunSource.STRAVA
            fun withAdidas(case: PathCase) = Spec(adidas, listOf(garmin to OK, adidas to case))
            mapOf(
                "only_garmin" to Spec(garmin, listOf(garmin to OK)),
                "add_adidas" to withAdidas(PathCase.STEP1),
                "looking" to withAdidas(PathCase.CHECKING),
                "wait_adidas" to withAdidas(PathCase.WAITING),
                "seen" to withAdidas(PathCase.READY),
                "both" to withAdidas(OK),
                "bad" to withAdidas(PathCase.RAN_NOT_SEEN),
                "stuck" to withAdidas(PathCase.STUCK_UNKNOWN),
                "three" to Spec(strava, listOf(garmin to OK, adidas to OK, strava to PathCase.WAITING)),
                "five" to Spec(
                    strava,
                    listOf(garmin to OK, adidas to OK, strava to PathCase.WAITING, RunSource.SAMSUNG to OK, RunSource.PIXEL to OK),
                ),
                "found" to Spec(garmin, listOf(garmin to OK, strava to PathCase.READY)),
                "old_two" to Spec(garmin, listOf(garmin to PathCase.OLD, adidas to OK)),
                "paused" to Spec(garmin, listOf(garmin to PathCase.STEP2, adidas to PathCase.STEP2)),
            )
        }
    }
}
