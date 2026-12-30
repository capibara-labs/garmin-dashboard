package com.ahilallevas.app.sources

import android.content.Context
import android.text.format.DateFormat
import android.text.format.DateUtils
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
import java.time.Instant
import java.util.Date
import java.util.Locale

/** What the screen of the path shows; [state] has a source picked. */
data class PathView(val state: PhoneState, val facts: PathFacts, val path: ConnectionPath) {
    val source: RunSource get() = state.source!!

    /** The other app whose runs are there, the newest first. */
    val otherOrigin: String?
        get() = state.read?.runs?.filterKeys { !source.counts(it) }?.maxByOrNull { it.value.end }?.key

    /** The source that other app is, when it is one of the list. */
    val otherSource: RunSource?
        get() = otherOrigin?.let { ConnectModel.knownApp(it) }?.let { app -> RunSource.entries.find { it.app == app } }

    companion object {
        fun of(state: PhoneState): PathView {
            val facts = PathGatherer.facts(state)
            return PathView(state, facts, ConnectionPath.of(facts))
        }
    }
}

/** What the buttons of the path screen do. */
class PathActions(
    val change: () -> Unit,
    val main: () -> Unit,
    val did: () -> Unit,
    val ran: () -> Unit,
    val openApp: () -> Unit,
    val showSteps: () -> Unit,
)

private fun chips(context: Context, meters: Double?, seconds: Long, end: Instant): List<String> {
    val locale: Locale = context.resources.configuration.locales[0]
    val at = Date.from(end)
    val time = DateFormat.getTimeFormat(context).format(at)
    val day = if (DateUtils.isToday(end.toEpochMilli())) {
        context.getString(R.string.path_today, time)
    } else {
        DateFormat.getMediumDateFormat(context).format(at)
    }
    return listOfNotNull(
        meters?.takeIf { it > 0 }?.let { String.format(locale, "%.2f km", it / 1000) },
        seconds.takeIf { it > 0 }?.let { DateUtils.formatElapsedTime(it) },
        day,
    )
}

/** The data beside the first link: what the server has, or else what the phone holds. */
private fun chipsOf(context: Context, view: PathView): List<String> {
    val case = view.path.case
    val arrived = case == PathCase.ARRIVED || case == PathCase.ARRIVED_NOT_COUNTED || case == PathCase.BACKGROUND_OFF
    if (arrived) return view.state.llegada?.let { chips(context, it.km * 1000, it.durationS, it.endedAt) } ?: emptyList()
    if (view.path.first != LinkLook.LIVE) return emptyList()
    val run = view.state.read?.let { PathGatherer.newest(view.source, it) } ?: return emptyList()
    return chips(context, run.meters, run.seconds, run.end)
}

/** «la app de tu reloj» can start a sentence: its first letter goes up, also after «¡». */
private fun capitalized(text: String): String {
    val at = text.indexOfFirst { it.isLetter() }
    return if (at < 0) text else text.substring(0, at) + text[at].uppercaseChar() + text.substring(at + 1)
}

/** [steps] = the person asked to see the steps here (for another app's runs). */
@Composable
fun PathScreen(view: PathView, offer: Boolean, steps: Boolean, actions: PathActions) {
    val context = LocalContext.current
    val source = view.source
    val app = source.label(context)
    val other = view.otherOrigin?.let { ConnectModel.appLabel(it) }.orEmpty()
    val path = view.path
    val text = caseText(path, view.state.llegada?.reason)

    @Composable
    fun say(id: Int) = capitalized(stringResource(id, app, other))

    TextButton(onClick = actions.change, contentPadding = PaddingValues(0.dp)) {
        Text(stringResource(R.string.path_change), color = Paleta.acento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    }
    Text(say(text.title), color = Paleta.tinta, fontSize = 25.sp, lineHeight = 29.sp, fontWeight = FontWeight.Bold, minLines = 2)
    Text(say(text.lead), color = Paleta.tinta2, fontSize = 15.sp, lineHeight = 21.sp, minLines = 3)
    val good = { look: LinkLook -> look == LinkLook.OK || look == LinkLook.LIVE }
    val data = chipsOf(context, view)
    // The distance travels down the live links, when it is known.
    val pill = data.firstOrNull { it.endsWith(" km") }
    PathPicture(
        nodes = listOf(
            PictureNode(if (source.isWatch) NodeIcon.WATCH else NodeIcon.RUNNER, capitalized(app), say(R.string.path_node_source), good(path.first)),
            PictureNode(NodeIcon.HEART, say(R.string.path_hub), say(R.string.path_node_health), good(path.second)),
            PictureNode(NodeIcon.US, say(R.string.path_us), say(R.string.path_node_us), false),
        ),
        links = listOf(
            PictureLink(path.first, say(text.first.head), say(text.first.body), data, pill),
            PictureLink(path.second, say(text.second.head), say(text.second.body), pill = pill),
        ),
    )
    Steps(view, steps, app)
    Column {
        MainButton(mainLabel(view, offer, app), enabled = path.case != PathCase.CHECKING, onClick = actions.main)
        when {
            path.case == PathCase.STEP1 && source.pkg != null -> LinkButton(stringResource(R.string.path_did), actions.did)
            path.case.offersRan ->
                LinkButton(stringResource(if (path.case.ranAgain) R.string.path_ran_again_button else R.string.path_ran_button), actions.ran)
            path.case == PathCase.RAN_NOT_SEEN && source.pkg != null -> LinkButton(say(R.string.path_open), actions.openApp)
            path.case == PathCase.OTHER_APP -> LinkButton(say(R.string.path_see_steps), actions.showSteps)
        }
    }
}

/** The steps of the link that is missing. */
@Composable
private fun Steps(view: PathView, asked: Boolean, app: String) {
    val case = view.path.case
    val id = when {
        case == PathCase.STEP1 || case == PathCase.DISTANCE_ONLY || (case == PathCase.OTHER_APP && asked) -> view.source.appSteps()
        case == PathCase.PERMISSION_DENIED -> R.string.path_steps_denied
        case == PathCase.RUN_WITHOUT_DISTANCE -> R.string.path_steps_distance
        case == PathCase.RAN_NOT_SEEN -> R.string.path_steps_ran
        else -> return
    }
    Panel { Text(stringResource(id, app), color = Paleta.tinta, fontSize = 15.sp, lineHeight = 22.sp) }
}

/** The one main button of each case. */
@Composable
private fun mainLabel(view: PathView, offer: Boolean, app: String): String {
    val source = view.source
    return when (view.path.action) {
        PathAction.PICK, PathAction.CHANGE_SOURCE -> {
            val other = view.otherSource.takeIf { view.path.case == PathCase.OTHER_APP }
            if (other != null) stringResource(R.string.path_run_with, other.label(LocalContext.current))
            else stringResource(R.string.path_pick_other)
        }
        PathAction.RUN_WITH_US -> stringResource(R.string.path_run_with_us)
        PathAction.INSTALL_HEALTH -> stringResource(R.string.fuentes_instalar)
        PathAction.OPEN_APP -> if (source.pkg != null) stringResource(R.string.path_open, app) else stringResource(R.string.path_did)
        PathAction.GIVE_PERMISSION -> stringResource(R.string.path_allow)
        PathAction.RETRY -> stringResource(R.string.path_retry)
        PathAction.HEALTH_SETTINGS -> stringResource(R.string.path_open_permissions)
        PathAction.STEPS -> when {
            view.path.case == PathCase.RUN_WITHOUT_DISTANCE -> stringResource(R.string.path_open, stringResource(R.string.path_hub))
            view.path.case == PathCase.DISTANCE_ONLY && source.pkg != null -> stringResource(R.string.path_open, app)
            else -> stringResource(R.string.path_check_again)
        }
        PathAction.RECONNECT -> stringResource(R.string.path_reconnect)
        PathAction.GIVE_BACKGROUND -> stringResource(R.string.path_allow_background)
        PathAction.NONE -> when (view.path.case) {
            PathCase.CHECKING -> stringResource(R.string.path_b_looking)
            PathCase.ARRIVED -> stringResource(R.string.path_see_run)
            PathCase.ARRIVED_NOT_COUNTED -> stringResource(if (offer) R.string.fuentes_seguir else R.string.path_done)
            else -> stringResource(R.string.path_check)
        }
    }
}
