package com.ahilallevas.app.sources

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/* «More options», folded under the picture: the steps, «Test my connection», the permissions, the help and «Disconnect». */

/** What the folded part shows. */
data class MoreState(
    val connected: Boolean,
    val connecting: Boolean,
    val granted: Set<String>,
    val read: TestRead?,
    val snapshot: ConnectSnapshot,
    val result: ConnectionCheck?,
    val checking: Boolean,
)

class MoreActions(
    val check: () -> Unit,
    val ask: (Set<String>, Boolean) -> Unit,
    val connect: () -> Unit,
    val openSettings: () -> Unit,
    val disconnect: () -> Unit,
    /** «Take it out of the picture»; null = this one stays. */
    val remove: (() -> Unit)? = null,
)

private fun appNames(apps: List<String>): String = apps.map { ConnectModel.appLabel(it) }.distinct().joinToString(", ")

/** [app] and [steps] = the chosen app's name and its own steps, to read them again. */
@Composable
fun MoreOptions(app: String, steps: Int, state: MoreState, actions: MoreActions) {
    var reading by remember(app) { mutableStateOf(false) }
    FoldRow(stringResource(R.string.path_see_steps, app), reading) { reading = !reading }
    if (reading) Panel { Text(stringResource(steps), color = Paleta.tinta, fontSize = 15.sp, lineHeight = 22.sp) }
    Panel {
        Text(stringResource(R.string.fuentes_estado_t), color = Paleta.acento, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
        if (state.connected) LastSync(state.snapshot) else BodyText(stringResource(R.string.fuentes_no_conectado))
        ConnectionTest(state.result, state.checking, actions.check)
    }
    Checklist(state, actions)
    Help(actions.openSettings)
    actions.remove?.let { remove ->
        OutlinedButton(onClick = remove, Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(R.string.path_remove), color = Paleta.tinta)
        }
        Text(stringResource(R.string.path_remove_note), color = Paleta.tinta2, fontSize = 13.sp)
    }
    if (state.connected) {
        OutlinedButton(onClick = actions.disconnect, Modifier.fillMaxWidth().height(48.dp)) {
            Text(stringResource(R.string.fuentes_desconectar), color = Paleta.tinta)
        }
        Text(stringResource(R.string.fuentes_desconectar_nota), color = Paleta.tinta2, fontSize = 13.sp)
    }
}

@Composable
private fun LastSync(s: ConnectSnapshot) {
    val now = Instant.now()
    s.connectedAt?.let {
        BodyText(stringResource(R.string.fuentes_desde, DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).format(it.atZone(ZoneId.systemDefault()))))
    }
    BodyText(s.lastSuccess?.let { stringResource(R.string.fuentes_ultima, agoText(ConnectModel.ago(now, it))) } ?: stringResource(R.string.fuentes_ultima_nunca))
    ConnectModel.errorKind(s.lastError)?.let { Text(stringResource(R.string.fuentes_error, errorText(it)), color = Paleta.error, fontSize = 15.sp) }
}

/** «Test my connection»: the four links are always on screen, with the same height before, during and after the test. */
@Composable
private fun ConnectionTest(r: ConnectionCheck?, checking: Boolean, check: () -> Unit) {
    Text(
        stringResource(
            when {
                checking -> R.string.prueba_running_text
                r == null -> R.string.prueba_intro
                r.outcome == CheckOutcome.WORKS -> R.string.prueba_works
                r.outcome == CheckOutcome.WAITING -> R.string.prueba_waiting
                else -> R.string.prueba_broken
            },
        ),
        color = Paleta.tinta, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.SemiBold, minLines = 3, maxLines = 3,
    )
    Column(Modifier.fillMaxWidth()) {
        for (step in CheckStep.entries) {
            HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
            CheckRow(step, r.takeIf { !checking }, checking)
        }
    }
    MainButton(stringResource(if (checking) R.string.prueba_running else if (r == null) R.string.prueba_run else R.string.prueba_again), !checking, check)
}

@Composable
private fun CheckRow(step: CheckStep, r: ConnectionCheck?, checking: Boolean) {
    val mark = r?.marks?.get(step)
    val color = when (mark) {
        CheckMark.OK -> Paleta.acento
        CheckMark.MISSING -> Paleta.error
        else -> Paleta.tinta2
    }
    Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        val filled = mark == CheckMark.OK || mark == CheckMark.MISSING
        Box(
            Modifier.size(28.dp).then(if (filled) Modifier.background(color, CircleShape) else Modifier.border(2.dp, color, CircleShape)).clearAndSetSemantics {},
            contentAlignment = Alignment.Center,
        ) {
            val sign = when (mark) {
                CheckMark.OK -> "✓"
                CheckMark.MISSING -> "!"
                CheckMark.WAITING -> "…"
                else -> ""
            }
            Text(sign, color = if (filled) Paleta.sobreAcento else color, fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
        Column(Modifier.weight(1f)) {
            Text(stringResource(stepName(step)), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
            Text(checkDetail(step, r, checking), color = color, fontSize = 13.sp, lineHeight = 17.sp, minLines = 3, maxLines = 3, overflow = TextOverflow.Ellipsis)
        }
    }
}

private fun stepName(step: CheckStep): Int = when (step) {
    CheckStep.CONNECTED -> R.string.prueba_connected
    CheckStep.WATCH -> R.string.prueba_watch
    CheckStep.SERVER -> R.string.prueba_server
    CheckStep.ARRIVED -> R.string.prueba_arrived
}

@Composable
private fun checkDetail(step: CheckStep, r: ConnectionCheck?, checking: Boolean): String {
    val mark = r?.marks?.get(step) ?: return stringResource(if (checking) R.string.prueba_running else R.string.prueba_untested)
    if (mark == CheckMark.BLOCKED) return stringResource(R.string.prueba_blocked)
    val ok = mark == CheckMark.OK
    return when (step) {
        CheckStep.CONNECTED -> stringResource(if (ok) R.string.prueba_connected_ok else R.string.prueba_connected_missing)
        CheckStep.WATCH -> {
            val v = r.verdict
            if (r.lastWithoutDistance) stringResource(R.string.prueba_watch_nodistance)
            else if (r.lastApp != null && r.lastDate != null) {
                val date = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT).format(r.lastDate.atZone(ZoneId.systemDefault()))
                stringResource(R.string.prueba_watch_ok, appNames(listOf(r.lastApp)), date)
            } else if (v is WatchVerdict.OtherApps) stringResource(R.string.reloj_otherapps_settings, appNames(v.apps))
            else stringResource(R.string.prueba_watch_missing)
        }
        CheckStep.SERVER -> stringResource(
            when (r.server) {
                ServerAnswer.OK -> R.string.prueba_server_ok
                ServerAnswer.OFFLINE -> R.string.prueba_server_offline
                ServerAnswer.REJECTED -> R.string.prueba_server_rejected
                ServerAnswer.DOWN, null -> R.string.prueba_server_down
            },
        )
        CheckStep.ARRIVED -> if (ok) stringResource(R.string.prueba_arrived_ok, appNames(r.arrivedApps)) else stringResource(R.string.prueba_arrived_waiting)
    }
}

/** «Give all» and one row per permission group. Nothing is all or nothing: what was given works. */
@Composable
private fun Checklist(state: MoreState, actions: MoreActions) {
    BodyText(stringResource(R.string.fuentes_elige))
    val top = ConnectModel.topButton(state.connected, state.granted)
    val label = when {
        state.connecting -> R.string.fuentes_conectando
        top == TopButton.GIVE_ALL -> R.string.fuentes_dar_todos
        top == TopButton.CONNECT -> R.string.fuentes_conectar
        else -> R.string.fuentes_ya_todos
    }
    MainButton(stringResource(label), enabled = !state.connecting && top != TopButton.ALL_GIVEN) {
        if (top == TopButton.CONNECT) actions.connect() else actions.ask(Permissions.ALL - state.granted, true)
    }
    Text(stringResource(R.string.fuentes_recomendado), Modifier.fillMaxWidth(), color = Paleta.tinta2, fontSize = 13.sp, textAlign = TextAlign.Center)
    Column(Modifier.fillMaxWidth()) {
        for (group in PermissionGroup.entries) {
            HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
            ChecklistRow(group, state, actions)
        }
    }
    Text(stringResource(R.string.fuentes_leemos_solo), color = Paleta.tinta2, fontSize = 13.sp)
}

/** Same height in every state: the second line always takes two lines and the button keeps its place when hidden. */
@Composable
private fun ChecklistRow(group: PermissionGroup, more: MoreState, actions: MoreActions) {
    val state = PermissionChecklist.rowState(group, more.granted, more.read)
    val given = state.mark != RowMark.NOT_GIVEN
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
        Mark(state.mark)
        Column(Modifier.weight(1f)) {
            Text(stringResource(groupName(group)), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
            Text(
                if (given) resultText(group, state) else stringResource(groupWhy(group)),
                color = if (state.mark.isFound) Paleta.acento else Paleta.tinta2,
                fontSize = 13.sp, lineHeight = 17.sp, minLines = 2, maxLines = 2, overflow = TextOverflow.Ellipsis,
            )
        }
        OutlinedButton(
            onClick = { actions.ask(group.missing(more.granted), false) },
            enabled = !given,
            border = BorderStroke(1.dp, Paleta.acento),
            contentPadding = PaddingValues(horizontal = 12.dp),
            modifier = if (given) Modifier.alpha(0f).clearAndSetSemantics {} else Modifier,
        ) { Text(stringResource(R.string.fuentes_dar_permiso), color = Paleta.acento, fontSize = 13.sp) }
    }
}

@Composable
private fun Mark(mark: RowMark) {
    val done = mark.isFound
    val shape = if (done) Modifier.background(Paleta.acento, CircleShape) else Modifier.border(2.dp, Paleta.tinta2, CircleShape)
    Box(Modifier.size(30.dp).then(shape), contentAlignment = Alignment.Center) {
        val sign = when (mark) {
            RowMark.FOUND, RowMark.FOUND_RESTING -> "✓"
            RowMark.NO_DATA, RowMark.NOT_SHARED -> "–"
            RowMark.NOT_GIVEN, RowMark.READING -> ""
        }
        Text(sign, color = if (done) Paleta.sobreAcento else Paleta.tinta2, fontSize = 16.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun resultText(group: PermissionGroup, state: RowState): String = when (state.mark) {
    RowMark.NOT_GIVEN -> ""
    RowMark.READING -> stringResource(R.string.fuentes_revisando)
    RowMark.NO_DATA -> stringResource(R.string.fuentes_sin_datos)
    RowMark.NOT_SHARED -> stringResource(R.string.fuentes_no_comparte)
    RowMark.FOUND_RESTING -> pluralStringResource(R.plurals.fuentes_hay_reposo, state.count, state.count)
    RowMark.FOUND -> when (group) {
        PermissionGroup.WORKOUTS -> pluralStringResource(R.plurals.fuentes_hay_entrenos, state.count, state.count)
        PermissionGroup.HEART_RATE -> pluralStringResource(R.plurals.fuentes_hay_pulso, state.total, state.count, state.total)
        PermissionGroup.SLEEP -> pluralStringResource(R.plurals.fuentes_hay_noches, state.count, state.count)
        PermissionGroup.HRV -> pluralStringResource(R.plurals.fuentes_hay_hrv, state.count, state.count)
        PermissionGroup.BACKGROUND -> stringResource(R.string.fuentes_activado)
    }
}

private fun groupName(group: PermissionGroup): Int = when (group) {
    PermissionGroup.WORKOUTS -> R.string.fuentes_grupo_entrenos
    PermissionGroup.HEART_RATE -> R.string.fuentes_grupo_pulso
    PermissionGroup.SLEEP -> R.string.fuentes_grupo_sueno
    PermissionGroup.HRV -> R.string.fuentes_grupo_hrv
    PermissionGroup.BACKGROUND -> R.string.fuentes_grupo_fondo
}

private fun groupWhy(group: PermissionGroup): Int = when (group) {
    PermissionGroup.WORKOUTS -> R.string.fuentes_porque_entrenos
    PermissionGroup.HEART_RATE -> R.string.fuentes_porque_pulso
    PermissionGroup.SLEEP -> R.string.fuentes_porque_sueno
    PermissionGroup.HRV -> R.string.fuentes_porque_hrv
    PermissionGroup.BACKGROUND -> R.string.fuentes_porque_fondo
}

/** «Your workouts do not show up?»: closed by default. */
@Composable
private fun Help(openSettings: () -> Unit) {
    var open by remember { mutableStateOf(false) }
    Panel {
        Row(Modifier.fillMaxWidth().clickable { open = !open }.padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(stringResource(R.string.fuentes_ayuda_t), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
            Text(if (open) "−" else "+", color = Paleta.acento, fontSize = 18.sp)
        }
        if (open) {
            HelpItem(R.string.fuentes_ayuda_samsung_t, R.string.fuentes_ayuda_samsung)
            HelpItem(R.string.fuentes_ayuda_pixel_t, R.string.fuentes_ayuda_pixel)
            OutlinedButton(onClick = openSettings, Modifier.fillMaxWidth().height(48.dp)) {
                Text(stringResource(R.string.fuentes_ayuda_hc_boton), color = Paleta.tinta)
            }
        }
    }
}

@Composable
private fun HelpItem(title: Int, text: Int) {
    Text(stringResource(title), color = Paleta.tinta, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    BodyText(stringResource(text))
}

@Composable
private fun agoText(a: Ago): String = when (a.unit) {
    Ago.Unit.NOW -> stringResource(R.string.fuentes_hace_ahora)
    Ago.Unit.MINUTES -> stringResource(R.string.fuentes_hace_min, a.n.toInt())
    Ago.Unit.HOURS -> stringResource(R.string.fuentes_hace_h, a.n.toInt())
    Ago.Unit.DAYS -> stringResource(R.string.fuentes_hace_d, a.n.toInt())
}

@Composable
private fun errorText(k: ErrorKind): String = stringResource(
    when (k) {
        ErrorKind.NO_PERMISSION -> R.string.fuentes_err_permiso
        ErrorKind.HEALTH_CONNECT -> R.string.fuentes_err_hc
        ErrorKind.NETWORK -> R.string.fuentes_err_red
        ErrorKind.SESSION -> R.string.fuentes_err_sesion
        ErrorKind.LIMIT -> R.string.fuentes_err_limite
        ErrorKind.SERVER -> R.string.fuentes_err_servidor
        ErrorKind.REJECTED -> R.string.fuentes_err_rechazado
        ErrorKind.OTHER -> R.string.fuentes_err_otro
    },
)
