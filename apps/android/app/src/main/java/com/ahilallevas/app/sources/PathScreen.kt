package com.ahilallevas.app.sources

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/** What the buttons of the tree screen do. */
class PathActions(
    val choose: (RunSource) -> Unit,
    val list: () -> Unit,
    val add: () -> Unit,
    val main: () -> Unit,
    val ran: () -> Unit,
    val openApp: () -> Unit,
)

/** The chosen source's title and line, the tree, its card and its buttons. */
@Composable
fun PathScreen(tree: TreeView, found: Boolean, actions: PathActions) {
    val context = LocalContext.current
    val view = tree.focused
    Title(heading(context, tree, found))
    Picture(context, tree, actions)
    SourceCard(context, tree)
    Column {
        MainButton(if (tree.paused) stringResource(R.string.path_reconnect) else mainLabel(context, view), enabled = view.path.case != PathCase.CHECKING, onClick = actions.main)
        val second = secondButton(context, tree, actions)
        // The slot is always there, so nothing below moves.
        if (second != null) LinkButton(second.first, second.second) else LinkSlot()
        LinkButton(stringResource(R.string.path_add), actions.add)
    }
}

@Composable
private fun Title(heading: Heading) = Column {
    Text(heading.title, color = Paleta.tinta, fontSize = 24.sp, lineHeight = 29.sp, fontWeight = FontWeight.Bold, minLines = 2)
    Text(heading.lead, Modifier.padding(top = 4.dp), color = Paleta.tinta2, fontSize = 15.sp, lineHeight = 21.sp, minLines = 3)
}

/**
 * Before any app or watch is known: one dotted node for them, Health and us. Connecting Health is what finds them
 * (docs/PLAN_ARBOL.md section 0).
 */
@Composable
fun EmptyScreen(view: PathView, main: () -> Unit) {
    val context = LocalContext.current
    val text = caseText(view.path)
    val title = if (view.path.case == PathCase.CHECKING) R.string.path_looking_apps_t else text.title
    Title(Heading(stringResource(title, ""), stringResource(text.lead, "")))
    val name = stringResource(R.string.path_your_sources)
    val link = text.second
    TreePicture(
        tops = listOf(TopSource(null, name, "", WordTone.QUIET, view.path.first, false, name)),
        more = null, branches = listOf(Road(view.path.first)), trunk = Road(view.path.second),
        hub = stringResource(R.string.path_hub), us = stringResource(R.string.path_us),
        trunkSaid = context.getString(
            R.string.path_a11y_link, context.getString(R.string.path_hub), context.getString(R.string.path_us),
            context.getString(link.head, ""), context.getString(link.body, ""),
        ),
        pick = {}, list = {},
    )
    val minimum = with(LocalDensity.current) { maxOf(132.dp, 132.sp.toDp()) }
    Box(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(Paleta.superficie).heightIn(min = minimum)
            .padding(horizontal = 16.dp, vertical = 14.dp),
    ) { CardBody(emptyCard(context, view), Modifier) }
    MainButton(mainLabel(context, view), enabled = view.path.case != PathCase.CHECKING, onClick = main)
}

@Composable
private fun LinkSlot() = Box(Modifier.alpha(0f).clearAndSetSemantics {}) { Text(" ", Modifier.fillMaxWidth().heightIn(min = 46.dp)) }

@Composable
private fun Picture(context: Context, tree: TreeView, actions: PathActions) {
    val look = tree.look
    val visible = look.visible.map { tree.view(it) }
    val tops = visible.map { v ->
        val word = look.words.getValue(v.source)
        val name = capitalized(v.source.label(context))
        val said = wordText(context, v, word)
        TopSource(
            v.source, name, said, toneOf(word), v.path.first, v.source == tree.focused.source,
            context.getString(R.string.path_a11y_source, name, said),
        )
    }
    val more = if (look.more > 0) {
        TopMore(look.more, context.getString(R.string.path_more_sources), context.getString(R.string.path_see_all), look.hiddenPending)
    } else {
        null
    }
    val branches = visible.map { Road(it.path.first, if (look.words.getValue(it.source) == SourceWord.ARRIVES) pillOf(context, it) else null) }
    // The distance also goes down the trunk: the chosen one's when it arrives, else that of the first that does.
    val carrier = (listOf(tree.focused) + tree.views).firstOrNull { look.words.getValue(it.source) == SourceWord.ARRIVES }
    val trunk = Road(look.trunk, carrier?.takeIf { look.trunk == LinkLook.LIVE }?.let { pillOf(context, it) })
    TreePicture(
        tops, more, branches, trunk,
        hub = stringResource(R.string.path_hub), us = stringResource(R.string.path_us), trunkSaid = trunkSentence(context, tree),
        pick = actions.choose, list = actions.list,
    )
}

/**
 * The card of the chosen source. It is as tall as the tallest card any source of the tree can need (its steps, or what
 * it says now), so choosing another one or a change of case moves nothing.
 */
@Composable
private fun SourceCard(context: Context, tree: TreeView) {
    val minimum = with(LocalDensity.current) { maxOf(132.dp, 132.sp.toDp()) }
    val shape = RoundedCornerShape(18.dp)
    Box(Modifier.fillMaxWidth().clip(shape).background(Paleta.superficie).heightIn(min = minimum).padding(horizontal = 16.dp, vertical = 14.dp)) {
        for (view in tree.views) {
            for (card in listOf(stepsCard(context, view.source), cardOf(context, view, tree.paused))) {
                CardBody(card, Modifier.alpha(0f).clearAndSetSemantics {})
            }
        }
        CardBody(cardOf(context, tree.focused, tree.paused), Modifier)
    }
}

@Composable
private fun CardBody(card: Card, modifier: Modifier) = Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
    Text(card.title, color = Paleta.tinta, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.SemiBold)
    card.body?.let { Text(it, color = Paleta.tinta2, fontSize = 15.sp, lineHeight = 21.sp) }
    card.steps?.let { Text(it, color = Paleta.tinta, fontSize = 15.sp, lineHeight = 21.sp) }
}

/** The one main button of each case. */
private fun mainLabel(context: Context, view: PathView): String {
    val source = view.state.source
    fun text(id: Int) = context.getString(id)
    return when (view.path.action) {
        PathAction.PICK, PathAction.CHANGE_SOURCE -> text(R.string.path_pick_other)
        PathAction.RUN_WITH_US -> text(R.string.path_run_with_us)
        PathAction.INSTALL_HEALTH -> text(R.string.fuentes_instalar)
        PathAction.OPEN_APP -> text(R.string.path_did)
        PathAction.GIVE_PERMISSION ->
            text(if (view.path.case == PathCase.CONNECT_HEALTH || view.path.case == PathCase.STEP2) R.string.path_connect else R.string.path_allow)
        PathAction.RETRY -> text(R.string.path_retry)
        PathAction.HEALTH_SETTINGS -> text(R.string.path_open_permissions)
        PathAction.STEPS -> when {
            view.path.case == PathCase.RUN_WITHOUT_DISTANCE -> context.getString(R.string.path_open, text(R.string.path_hub))
            view.path.case == PathCase.DISTANCE_ONLY && source?.pkg != null -> context.getString(R.string.path_open, source.label(context))
            else -> text(R.string.path_check_again)
        }
        PathAction.RECONNECT -> text(R.string.path_reconnect)
        PathAction.GIVE_BACKGROUND -> text(R.string.path_allow_background)
        PathAction.NONE -> when (view.path.case) {
            PathCase.CHECKING -> text(R.string.path_b_looking)
            PathCase.ARRIVED -> text(R.string.path_see_run)
            PathCase.OLD, PathCase.ARRIVED_NOT_COUNTED, PathCase.READY, PathCase.WAITING, PathCase.WAITING_UNCONFIRMED -> text(R.string.path_go)
            else -> text(R.string.path_check)
        }
    }
}

/** The quieter second button, when the case has one. */
private fun secondButton(context: Context, tree: TreeView, actions: PathActions): Pair<String, () -> Unit>? {
    val view = tree.focused
    val case = view.path.case
    val canOpen = view.source.pkg != null && view.state.installed != false
    val open = context.getString(R.string.path_open, view.source.label(context))
    return when {
        case == PathCase.STEP1 && canOpen -> open to actions.openApp
        case.offersRan ->
            context.getString(if (case.ranAgain) R.string.path_ran_again_button else R.string.path_ran_button) to actions.ran
        case == PathCase.RAN_NOT_SEEN && canOpen -> open to actions.openApp
        else -> null
    }
}
