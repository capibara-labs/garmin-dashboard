package com.ahilallevas.app.sources

import android.content.Context
import android.text.format.DateFormat
import android.text.format.DateUtils
import com.ahilallevas.app.R
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.util.Date
import java.util.Locale

/* The words of the tree screen that depend on the whole tree or on the data of a run. */

/** Title and line above the tree, about the chosen source. */
data class Heading(val title: String, val lead: String)

/** The card of one source: what it is, a line, and the steps when there are some. */
data class Card(val title: String, val body: String? = null, val steps: String? = null)

/** «la app de tu reloj» can start a sentence: its first letter goes up, also after «¡». */
fun capitalized(text: String): String {
    val at = text.indexOfFirst { it.isLetter() }
    return if (at < 0) text else text.substring(0, at) + text[at].uppercaseChar() + text.substring(at + 1)
}

/** «Garmin and Strava», «Garmin, Strava and 2 more». */
private fun names(context: Context, list: List<String>): String = when (list.size) {
    1 -> list[0]
    2 -> context.getString(R.string.path_names_two, list[0], list[1])
    3 -> context.getString(R.string.path_names_three, list[0], list[1], list[2])
    else -> context.getString(R.string.path_names_more, list[0], list[1], list.size - 2)
}

/** «We found runs from Garmin and Strava», when they are there without anyone having picked them. */
private fun foundHeading(context: Context, tree: TreeView): Heading? {
    if (tree.focused.path.case !in setOf(PathCase.ARRIVED, PathCase.READY, PathCase.OLD)) return null
    val found = tree.views.filter { it.facts.own != null || it.facts.arrived != null }.map { it.source.label(context) }
    if (found.isEmpty()) return null
    return Heading(context.getString(R.string.path_found_t, names(context, found)), context.getString(R.string.path_found_l))
}

/** «Garmin is still fine», about the other sources that are; empty when there is none. */
private fun others(context: Context, tree: TreeView): String {
    val fine = tree.views.filter {
        it.source != tree.focused.source &&
            tree.look.words.getValue(it.source) in setOf(SourceWord.ARRIVES, SourceWord.CONNECTED)
    }.map { it.source.label(context) }.take(2)
    return when (fine.size) {
        0 -> ""
        1 -> capitalized(context.getString(R.string.path_still_one, fine[0]))
        else -> capitalized(context.getString(R.string.path_still_two, fine[0], fine[1]))
    }
}

/** [found] = the tree has just filled itself. */
fun heading(context: Context, tree: TreeView, found: Boolean): Heading {
    val view = tree.focused
    val app = view.source.label(context)
    fun say(id: Int) = capitalized(context.getString(id, app))
    if (tree.paused) return Heading(context.getString(R.string.path_paused_t), context.getString(R.string.path_paused_l))
    if (found) foundHeading(context, tree)?.let { return it }
    val text = caseText(view.path, view.state.llegada?.reason)
    val rest = others(context, tree)
    fun after(line: String) = listOf(rest, line).filter { it.isNotEmpty() }.joinToString(" ")
    return when (view.path.case) {
        PathCase.STEP1, PathCase.WAITING, PathCase.WAITING_UNCONFIRMED -> Heading(say(text.title), after(say(text.lead)))
        PathCase.CHECKING -> Heading(say(text.title), rest.ifEmpty { say(text.lead) })
        PathCase.RAN_NOT_SEEN -> Heading(say(text.title), rest.ifEmpty { say(text.lead) })
        PathCase.ARRIVED -> {
            val all = tree.views.size
            val allArrive = tree.look.words.values.all { it == SourceWord.ARRIVES }
            when {
                all == 1 -> Heading(say(text.title), say(text.lead))
                allArrive -> Heading(
                    context.resources.getQuantityString(R.plurals.path_all_arrive_t, all, all), context.getString(R.string.path_all_arrive_l),
                )
                else -> Heading(say(text.title), say(R.string.path_arrived_among_l))
            }
        }
        else -> Heading(say(text.title), say(text.lead))
    }
}

private fun ago(context: Context, view: PathView): String = longAgo(context, view.newestMinutes ?: ConnectionPath.OLD_MINUTES)

/** «5 weeks ago», «3 months ago»: for a source whose last run is old. */
private fun longAgo(context: Context, minutes: Long): String {
    val days = (minutes / (24 * 60)).toInt()
    val res = context.resources
    return if (days < 60) res.getQuantityString(R.plurals.path_weeks_ago, days / 7, days / 7)
    else res.getQuantityString(R.plurals.path_months_ago, days / 30, days / 30)
}

fun wordText(context: Context, view: PathView, word: SourceWord): String = when (word) {
    SourceWord.CONNECTED -> context.getString(R.string.path_word_connected)
    SourceWord.ON_THE_WAY -> context.getString(R.string.path_word_on_the_way)
    SourceWord.LOOKING -> context.getString(R.string.path_word_looking)
    SourceWord.PAUSED -> context.getString(R.string.path_word_paused)
    SourceWord.TO_CONNECT -> context.getString(R.string.path_word_to_connect)
    SourceWord.STUCK -> context.getString(R.string.path_word_stuck)
    SourceWord.ARRIVES -> context.getString(R.string.path_word_arrives)
    SourceWord.OLD -> context.getString(R.string.path_word_old, ago(context, view))
    SourceWord.CUT -> context.getString(R.string.path_word_cut)
    SourceWord.RUN -> context.getString(R.string.path_word_run)
}

fun toneOf(word: SourceWord): WordTone = when (word) {
    SourceWord.ARRIVES, SourceWord.CONNECTED, SourceWord.ON_THE_WAY -> WordTone.GOOD
    SourceWord.CUT, SourceWord.STUCK -> WordTone.BAD
    else -> WordTone.QUIET
}

private fun locale(context: Context): Locale = context.resources.configuration.locales[0]

private fun km(context: Context, meters: Double?): String? =
    meters?.takeIf { it > 0 }?.let { String.format(locale(context), "%.2f km", it / 1000) }

/** What travels down the tree: the distance of the newest run the server has, or else the phone's. */
fun pillOf(context: Context, view: PathView): String? = km(context, view.state.llegada?.let { it.km * 1000 })
    ?: km(context, view.state.read?.let { PathGatherer.newest(view.source, it, view.state.onlyWatch) }?.meters)

/** «today», «yesterday», «4 days ago». */
private fun daysAgo(context: Context, end: Instant, now: Instant): String {
    val zone = ZoneId.systemDefault()
    val days = Duration.between(end.atZone(zone).toLocalDate().atStartOfDay(), now.atZone(zone).toLocalDate().atStartOfDay()).toDays().toInt()
    return when {
        days <= 0 -> context.getString(R.string.path_day_today)
        days == 1 -> context.getString(R.string.path_day_yesterday)
        else -> context.resources.getQuantityString(R.plurals.path_days_ago, days, days)
    }
}

/** The data of the run that is being talked about, in one line. */
private fun runLine(context: Context, view: PathView): String? {
    val arrived = view.path.case in setOf(PathCase.ARRIVED, PathCase.ARRIVED_NOT_COUNTED, PathCase.BACKGROUND_OFF)
    fun line(meters: Double?, seconds: Long, end: Instant): String {
        val at = Date.from(end)
        val time = DateFormat.getTimeFormat(context).format(at)
        val day = if (DateUtils.isToday(end.toEpochMilli())) context.getString(R.string.path_today, time)
        else DateFormat.getMediumDateFormat(context).format(at)
        return listOfNotNull(km(context, meters), seconds.takeIf { it > 0 }?.let { DateUtils.formatElapsedTime(it) }, day)
            .joinToString(" · ")
    }
    if (arrived) return view.state.llegada?.let { line(it.km * 1000, it.durationS, it.endedAt) }
    if (view.path.first != LinkLook.LIVE) return null
    val run = view.state.read?.let { PathGatherer.newest(view.source, it, view.state.onlyWatch) } ?: return null
    return line(run.meters, run.seconds, run.end)
}

/** The app's own steps, without the fine print (that stays under «More options»). */
private fun steps(context: Context, source: RunSource): String = context.getString(source.appSteps()).substringBefore("\n\n")

fun stepsCard(context: Context, source: RunSource) =
    Card(context.getString(R.string.path_card_steps, source.label(context)), steps = steps(context, source))

/** [paused] = the whole tree waits for one tap: a source that had arrived says so. */
fun cardOf(context: Context, view: PathView, paused: Boolean): Card {
    val source = view.source
    val app = source.label(context)
    val llegada = view.state.llegada
    fun say(id: Int) = capitalized(context.getString(id, app))
    val text = caseText(view.path, llegada?.reason)
    fun link(link: LinkText, extra: String? = null, steps: String? = null) =
        Card(say(link.head), listOfNotNull(say(link.body), extra).joinToString("\n"), steps)

    if (paused && view.path.case == PathCase.STEP2 && llegada != null) {
        val meters = km(context, llegada.km * 1000)
        val day = daysAgo(context, llegada.endedAt, view.state.now)
        return Card(say(R.string.path_card_paused_t), context.getString(R.string.path_card_paused, listOfNotNull(meters, day).joinToString(", ")))
    }
    return when (view.path.case) {
        PathCase.STEP1 -> stepsCard(context, source)
        PathCase.CHECKING -> Card(context.getString(R.string.path_card_looking_t), say(R.string.path_card_looking))
        PathCase.WAITING, PathCase.WAITING_UNCONFIRMED -> Card(say(R.string.path_card_waiting_t), say(R.string.path_card_waiting))
        PathCase.READY -> {
            val run = view.state.read?.let { PathGatherer.newest(source, it, view.state.onlyWatch) }
            val latest = run?.let {
                context.getString(
                    R.string.path_card_ready_latest,
                    listOfNotNull(daysAgo(context, it.end, view.state.now), km(context, it.meters)).joinToString(": "),
                )
            }
            Card(say(R.string.path_card_ready_t), listOfNotNull(latest, context.getString(R.string.path_card_ready)).joinToString(" "))
        }
        PathCase.ARRIVED -> {
            val last = llegada?.let {
                val day = daysAgo(context, it.endedAt, view.state.now)
                context.getString(R.string.path_card_arrived_last, listOfNotNull(km(context, it.km * 1000), day).joinToString(", "))
            }
            Card(say(R.string.path_card_arrived_t), listOfNotNull(last, context.getString(R.string.path_card_arrived)).joinToString(" "))
        }
        PathCase.OLD -> Card(
            capitalized(context.getString(R.string.path_card_old_t, app, ago(context, view))), context.getString(R.string.path_card_old),
            steps(context, source),
        )
        PathCase.RAN_NOT_SEEN ->
            Card(context.getString(R.string.path_card_ran_t), steps = context.getString(R.string.path_steps_ran, app))
        PathCase.PERMISSION_DENIED -> link(text.second, steps = context.getString(R.string.path_steps_denied))
        PathCase.RUN_WITHOUT_DISTANCE -> link(text.first, steps = context.getString(R.string.path_steps_distance, app))
        PathCase.DISTANCE_ONLY -> link(text.first, steps = steps(context, source))
        PathCase.APP_MISSING, PathCase.INCOMPATIBLE -> link(text.first)
        PathCase.ARRIVED_NOT_COUNTED -> Card(say(R.string.path_not_counted_b), runLine(context, view))
        else -> link(text.second, runLine(context, view))
    }
}

/** The sentence a screen reader says for the trunk. */
fun trunkSentence(context: Context, tree: TreeView): String {
    // The link of the chosen source, or of the first one that shows what the trunk looks like.
    val view = (listOf(tree.focused) + tree.views).firstOrNull { it.path.second == tree.look.trunk } ?: tree.focused
    val link = caseText(view.path, view.state.llegada?.reason).second
    val app = view.source.label(context)
    return context.getString(
        R.string.path_a11y_link, context.getString(R.string.path_hub), context.getString(R.string.path_us),
        context.getString(link.head, app), context.getString(link.body, app),
    )
}

/** The card while nothing is found or picked: what the one permission is for, or what is in the way. */
fun emptyCard(context: Context, view: PathView): Card = when (view.path.case) {
    PathCase.CONNECT_HEALTH -> Card(context.getString(R.string.path_card_health_t), context.getString(R.string.fuentes_leemos_solo))
    PathCase.CHECKING -> Card(context.getString(R.string.path_card_looking_t), context.getString(R.string.path_card_looking_apps))
    else -> {
        val link = caseText(view.path).second
        val steps = if (view.path.case == PathCase.PERMISSION_DENIED) context.getString(R.string.path_steps_denied) else null
        Card(context.getString(link.head), context.getString(link.body), steps)
    }
}
