package com.ahilallevas.app.sources

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.rememberScrollState
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.TemaApp
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

/**
 * Debug only: one case of the connect screen with made-up facts, to look at it without a watch or a server.
 * `adb shell am start -S -n com.ahilallevas.app/.sources.PathGalleryActivity --es case arrived --es theme dark`
 * Cases: `question` or the id of a [PathCase]. Language and font size are the system's.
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
        val view = PathCase.entries.find { it.id == name && it != PathCase.CHOOSE }?.let { PathView.of(state(it)) }
        check(view == null || view.path.case.id == name) { "$name gives ${view?.path?.case?.id}" }
        setContent {
            BarrasDelTema(this)
            ConnectPage(rememberScrollState()) {
                if (view == null) {
                    PathQuestion(reconnect = false, stillOn = false, pick = {}, alone = {})
                } else {
                    PathBody(view, offer, steps = false, more = false, onMore = {}, close = {}, actions = NOTHING) {}
                }
            }
        }
    }

    /** What the phone would hold for each case. */
    private fun state(case: PathCase): PhoneState {
        val now = Instant.now()
        val morning = LocalDate.now().atTime(LocalTime.of(7, 30)).atZone(ZoneId.systemDefault()).toInstant()
        val end = if (morning.isBefore(now)) morning else now.minusSeconds(300)
        val source = if (case == PathCase.INCOMPATIBLE) RunSource.APPLE else RunSource.STRAVA
        val connected = PhoneState(
            source = source, now = end.plusSeconds(300), installed = true, claimedAt = end.minusSeconds(3600), granted = Permissions.ALL,
            connected = true, connectedAt = end.minusSeconds(3600), read = TestRead(), server = PathServer.OK,
        )
        fun run(origin: String = "com.strava", meters: Double? = 5040.0) =
            TestRead(workouts = 1, apps = listOf(origin), runs = mapOf(origin to RunSeen(end, meters == null, meters, 2476)))
        val withRun = connected.copy(read = run())
        fun there(counts: Boolean) = Llegada("com.strava", 5.04, 2476, end, counts, if (counts) null else "ritmo")
        val arrived = withRun.copy(llegada = there(true))
        return when (case) {
            PathCase.CHOOSE, PathCase.INCOMPATIBLE -> connected.copy(connected = false, granted = emptySet(), claimedAt = null)
            PathCase.HEALTH_UNSUPPORTED -> connected.copy(health = PathHealth.UNSUPPORTED, connected = false)
            PathCase.HEALTH_MISSING -> connected.copy(health = PathHealth.MISSING, connected = false)
            PathCase.APP_MISSING -> connected.copy(installed = false)
            PathCase.STEP1 -> connected.copy(connected = false, granted = emptySet(), claimedAt = null)
            PathCase.STEP2 -> connected.copy(connected = false, granted = emptySet())
            PathCase.CONNECT_FAILED -> connected.copy(connected = false, server = PathServer.OFFLINE)
            PathCase.PERMISSION_DENIED -> connected.copy(granted = Permissions.ALL - Kind.SESSION.permission)
            PathCase.PERMISSION_DISTANCE -> connected.copy(granted = Permissions.ALL - Kind.DISTANCE.permission)
            PathCase.ACCOUNT -> connected.copy(server = PathServer.REJECTED)
            PathCase.CHECKING -> connected.copy(read = null)
            PathCase.RUN_WITHOUT_DISTANCE -> connected.copy(read = run(meters = null))
            PathCase.ON_THE_WAY -> withRun
            PathCase.STUCK_OFFLINE -> withRun.copy(server = PathServer.OFFLINE)
            PathCase.STUCK_SERVER -> withRun.copy(server = PathServer.DOWN)
            PathCase.STUCK_UNKNOWN -> withRun.copy(now = end.plusSeconds(7200))
            PathCase.ARRIVED -> arrived
            PathCase.ARRIVED_NOT_COUNTED -> withRun.copy(llegada = there(false))
            PathCase.BACKGROUND_OFF -> arrived.copy(granted = Permissions.ALL - Permissions.BACKGROUND)
            PathCase.READY -> withRun.copy(connectedAt = end.plusSeconds(60))
            PathCase.DISTANCE_ONLY -> connected.copy(read = TestRead(distanceOnly = true))
            PathCase.OTHER_APP -> connected.copy(read = run("com.garmin.android.apps.connectmobile"))
            PathCase.RAN_NOT_SEEN -> connected.copy(ranAt = end)
            PathCase.WAITING, PathCase.WAITING_UNCONFIRMED -> connected
        }
    }

    private companion object {
        val NOTHING = PathActions(change = {}, main = {}, did = {}, ran = {}, openApp = {}, showSteps = {})
    }
}
