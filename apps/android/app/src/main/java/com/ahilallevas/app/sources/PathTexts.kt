package com.ahilallevas.app.sources

import android.content.Context
import com.ahilallevas.app.R

/*
 * What each case says. Everything is a string resource; the argument of all of them is the app or watch (%1$s).
 */

/** Heading and text of one link. */
data class LinkText(val head: Int, val body: Int)

data class CaseText(val title: Int, val lead: Int, val first: LinkText, val second: LinkText)

/** The name of the app that saves the runs. */
fun RunSource.label(context: Context): String = when (this) {
    RunSource.APPLE -> context.getString(R.string.path_apple)
    RunSource.OTHER -> context.getString(R.string.path_your_watch_app)
    RunSource.PIXEL -> "Google Health (Fitbit)"   // alone it reads like Health Connect, which is right below it
    else -> app?.label ?: name
}

/** The name in the list of «What do you run with?». */
fun RunSource.listName(): Int = when (this) {
    RunSource.ADIDAS -> R.string.path_adidas
    RunSource.STRAVA -> R.string.path_strava
    RunSource.APPLE -> R.string.path_apple
    RunSource.GARMIN -> R.string.path_garmin
    RunSource.SAMSUNG -> R.string.reloj_samsung_name
    RunSource.PIXEL -> R.string.reloj_pixel_name
    RunSource.HUAWEI -> R.string.reloj_huawei_name
    RunSource.XIAOMI -> R.string.reloj_xiaomi_name
    RunSource.SUUNTO -> R.string.reloj_suunto_name
    RunSource.AMAZFIT -> R.string.reloj_amazfit_name
    RunSource.POLAR -> R.string.reloj_polar_name
    RunSource.COROS -> R.string.reloj_coros_name
    RunSource.OTHER -> R.string.reloj_other_name
}

/** What to turn on in the app itself so it saves to Health Connect. */
fun RunSource.appSteps(): Int = when (this) {
    RunSource.ADIDAS -> R.string.connect_steps_adidas
    RunSource.STRAVA -> R.string.connect_steps_strava
    RunSource.APPLE -> R.string.reloj_apple_steps
    RunSource.GARMIN -> R.string.reloj_garmin_steps
    RunSource.SAMSUNG -> R.string.reloj_samsung_steps
    RunSource.PIXEL -> R.string.reloj_pixel_steps
    RunSource.HUAWEI -> R.string.reloj_huawei_steps
    RunSource.XIAOMI -> R.string.reloj_xiaomi_steps
    RunSource.SUUNTO -> R.string.reloj_suunto_steps
    RunSource.AMAZFIT -> R.string.reloj_amazfit_steps
    RunSource.POLAR -> R.string.reloj_polar_steps
    RunSource.COROS -> R.string.reloj_coros_steps
    RunSource.OTHER -> R.string.reloj_other_steps
}

/** Why the server does not count a run that arrived (`motivo`). */
fun notCounted(reason: String?): Int = when (reason) {
    "duplicada" -> R.string.path_not_counted_duplicate
    "ritmo" -> R.string.path_not_counted_pace
    "sin_pulso" -> R.string.path_not_counted_pulse
    "a_mano" -> R.string.path_not_counted_manual
    else -> R.string.path_not_counted_other
}

private fun link(head: Int, body: Int) = LinkText(head, body)

/** [reason] is only used when a run arrived and does not count. */
fun caseText(path: ConnectionPath, reason: String? = null): CaseText {
    val step1 = link(R.string.path_h_step1, R.string.path_b_step1)
    val step2 = link(R.string.path_h_step2, R.string.path_b_step2)
    val unchecked = link(R.string.path_h_unchecked, R.string.path_b_when_permitted)
    val canRead = link(R.string.path_h_ok, R.string.path_b_can_read)
    val sawRun = link(R.string.path_h_ok, R.string.path_b_saw_runs)
    val thisSide = link(R.string.path_h_ok, R.string.path_b_this_side)
    val should = link(R.string.path_h_should, R.string.path_b_next_run)
    val looking = link(R.string.path_h_unproven, R.string.path_b_looking)
    return when (path.case) {
        PathCase.CHOOSE -> CaseText(R.string.path_q_title, R.string.path_q_text, step1, step2)
        PathCase.CONNECT_HEALTH -> CaseText(R.string.path_connect_health_t, R.string.path_connect_health_l, step1, step2)
        PathCase.OLD -> CaseText(R.string.path_old_t, R.string.path_old_l, should, canRead)
        PathCase.INCOMPATIBLE -> CaseText(
            R.string.path_incompatible_t, R.string.path_incompatible_l,
            link(R.string.path_h_cut, R.string.path_incompatible_a), link(R.string.path_h_cant, R.string.path_incompatible_b),
        )
        PathCase.HEALTH_UNSUPPORTED -> CaseText(
            R.string.path_unsupported_t, R.string.path_unsupported_l,
            link(R.string.path_h_step1, R.string.path_unsupported_a), link(R.string.path_h_cut, R.string.path_unsupported_b),
        )
        PathCase.HEALTH_MISSING -> CaseText(
            R.string.path_hc_missing_t, R.string.path_hc_missing_l,
            link(R.string.path_h_step1, R.string.path_hc_missing_a), link(R.string.path_h_stops, R.string.path_hc_missing_b),
        )
        PathCase.APP_MISSING -> CaseText(
            R.string.path_app_missing_t, R.string.path_app_missing_l,
            link(R.string.path_h_stops, R.string.path_app_missing_a), if (path.second == LinkLook.OK) canRead else step2,
        )
        PathCase.STEP1 -> CaseText(R.string.path_step1_t, R.string.path_step1_l, step1, step2)
        PathCase.STEP2 -> CaseText(
            R.string.path_connect_health_t, R.string.path_connect_health_l,
            link(R.string.path_h_unchecked, R.string.path_b_later), step2,
        )
        PathCase.CONNECT_FAILED -> CaseText(
            R.string.path_connect_failed_t, R.string.path_connect_failed_l,
            unchecked, link(R.string.path_h_stops, R.string.path_connect_failed_b),
        )
        PathCase.PERMISSION_DENIED -> CaseText(
            R.string.path_denied_t, R.string.path_denied_l, unchecked, link(R.string.path_h_stops, R.string.path_denied_b),
        )
        PathCase.PERMISSION_DISTANCE -> CaseText(
            R.string.path_no_distance_t, R.string.path_no_distance_l, unchecked, link(R.string.path_h_stops, R.string.path_no_distance_b),
        )
        PathCase.ACCOUNT -> CaseText(
            R.string.path_account_t, R.string.path_account_l,
            if (path.first == LinkLook.ASSUMED) link(R.string.path_h_unproven, R.string.path_b_next_run) else sawRun,
            link(R.string.path_h_stops, R.string.path_account_b),
        )
        PathCase.CHECKING -> CaseText(R.string.path_looking_t, R.string.path_looking_l, looking, looking)
        PathCase.WAITING -> CaseText(R.string.path_waiting_t, R.string.path_waiting_l, should, canRead)
        PathCase.WAITING_UNCONFIRMED -> CaseText(
            R.string.path_waiting_t, R.string.path_unconfirmed_l, should, link(R.string.path_h_unproven, R.string.path_unconfirmed_b),
        )
        PathCase.RAN_NOT_SEEN -> CaseText(
            R.string.path_ran_t, R.string.path_ran_l, link(R.string.path_h_stops, R.string.path_ran_a), thisSide,
        )
        PathCase.DISTANCE_ONLY -> CaseText(
            R.string.path_distance_only_t, R.string.path_distance_only_l,
            link(R.string.path_h_norun, R.string.path_distance_only_a), thisSide,
        )
        PathCase.RUN_WITHOUT_DISTANCE -> CaseText(
            R.string.path_run_no_distance_t, R.string.path_run_no_distance_l,
            link(R.string.path_h_nodistance, R.string.path_run_no_distance_a), thisSide,
        )
        PathCase.READY -> CaseText(R.string.path_ready_t, R.string.path_ready_l, sawRun, canRead)
        PathCase.ON_THE_WAY -> CaseText(
            R.string.path_on_the_way_t, R.string.path_on_the_way_l, sawRun, link(R.string.path_h_onway, R.string.path_on_the_way_b),
        )
        PathCase.STUCK_OFFLINE -> CaseText(
            R.string.path_stuck_offline_t, R.string.path_stuck_offline_l,
            sawRun, link(R.string.path_h_offline, R.string.path_stuck_offline_b),
        )
        PathCase.STUCK_SERVER -> CaseText(
            R.string.path_stuck_server_t, R.string.path_stuck_server_l,
            sawRun, link(R.string.path_h_noanswer, R.string.path_stuck_server_b),
        )
        PathCase.STUCK_UNKNOWN -> CaseText(
            R.string.path_stuck_unknown_t, R.string.path_stuck_unknown_l,
            sawRun, link(R.string.path_h_notyet, R.string.path_stuck_unknown_b),
        )
        PathCase.ARRIVED -> CaseText(
            R.string.path_arrived_t, R.string.path_arrived_l, sawRun, link(R.string.path_h_ok, R.string.path_arrived_b),
        )
        PathCase.ARRIVED_NOT_COUNTED -> CaseText(
            R.string.path_not_counted_t, notCounted(reason), sawRun, link(R.string.path_h_ok, R.string.path_not_counted_b),
        )
        PathCase.BACKGROUND_OFF -> CaseText(
            R.string.path_background_t, R.string.path_background_l,
            sawRun, link(R.string.path_h_openonly, R.string.path_background_b),
        )
    }
}
