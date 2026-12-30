package com.ahilallevas.app.sources

/**
 * The path «app or watch -> Health Connect -> Ahí la Llevas» (docs/PLAN_CONECTAR.md). Pure: what the phone knows goes in
 * as [PathFacts], and out comes the case, how each of the two links looks, and the one action to offer. The authority is
 * apps/shared/connection_cases.json, shared with iOS and the web; the iOS values exist so the whole table can be checked.
 */
enum class PathPlatform { ANDROID, IOS }

enum class PathHealth { OK, UNSUPPORTED, MISSING }

/** ASKED is the iPhone, which never says whether reading was refused. */
enum class PathPermission { NONE, DENIED, NO_DISTANCE, ASKED, OK }

enum class PathServer { OK, OFFLINE, DOWN, REJECTED, SESSION }

/** The newest run or walk of the chosen app that the phone can read. */
data class OwnRun(val afterConnect: Boolean, val noDistance: Boolean, val minutes: Long)

/** What the server has of the chosen app; [older] = the phone holds a newer run than that one. */
/** [minutes] = its age; null = unknown, taken as recent. */
data class Arrived(val counts: Boolean, val older: Boolean = false, val minutes: Long? = null)

data class PathFacts(
    val platform: PathPlatform = PathPlatform.ANDROID,
    /** What the person runs with; null = not picked yet. */
    val source: RunSource?,
    val health: PathHealth = PathHealth.OK,
    /** Whether the chosen app is on the phone; null = cannot tell. */
    val installed: Boolean? = null,
    /** The person said the app's own step is done. */
    val claimed: Boolean = false,
    val permission: PathPermission = PathPermission.NONE,
    /** Reading with the app closed; null = the platform has no such permission. */
    val background: Boolean? = null,
    val connected: Boolean = false,
    /** The test read has answered. */
    val read: Boolean = false,
    val own: OwnRun? = null,
    /** Runs or walks of other apps are there: on an iPhone that proves reading works. */
    val others: Boolean = false,
    /** The chosen app saves distance but no workout. */
    val distanceOnly: Boolean = false,
    /** Null = nothing is known about the server. */
    val server: PathServer? = null,
    val arrived: Arrived? = null,
    /** The person said «I ran and it does not show». */
    val ran: Boolean = false,
)

/** [LIVE] = proven with a run of theirs. */
enum class LinkLook { OFF, ASSUMED, OK, LIVE, BROKEN }

enum class PathAction {
    PICK, RUN_WITH_US, INSTALL_HEALTH, CHANGE_SOURCE, OPEN_APP, GIVE_PERMISSION, RETRY, HEALTH_SETTINGS, STEPS, RECONNECT, GIVE_BACKGROUND, NONE,
}

enum class PathCase {
    CHOOSE, CONNECT_HEALTH, INCOMPATIBLE, HEALTH_UNSUPPORTED, HEALTH_MISSING, APP_MISSING, STEP1, STEP2, CONNECT_FAILED,
    PERMISSION_DENIED, PERMISSION_DISTANCE, ACCOUNT, CHECKING, RUN_WITHOUT_DISTANCE, ON_THE_WAY, STUCK_OFFLINE, STUCK_SERVER,
    STUCK_UNKNOWN, ARRIVED, ARRIVED_NOT_COUNTED, OLD, BACKGROUND_OFF, READY, DISTANCE_ONLY, RAN_NOT_SEEN, WAITING,
    WAITING_UNCONFIRMED;

    val id: String get() = name.lowercase()

    /** Something the person still has to do or see: reported once a day. */
    val isGood: Boolean get() = this == ARRIVED || this == READY || this == WAITING || this == WAITING_UNCONFIRMED || this == ON_THE_WAY || this == OLD

    /** «I ran and it does not show» is offered here: that something arrived before does not prove that it still does. */
    val offersRan: Boolean get() = this == WAITING || this == WAITING_UNCONFIRMED || this == READY || this == OLD || ranAgain

    /** Something already arrived here, so the button says «I ran again». */
    val ranAgain: Boolean get() = this == ARRIVED || this == ARRIVED_NOT_COUNTED || this == BACKGROUND_OFF
}

/** [first] is the link app -> Health, [second] Health -> Ahí la Llevas. */
data class ConnectionPath(val case: PathCase, val first: LinkLook, val second: LinkLook, val action: PathAction) {
    companion object {
        /** After this many minutes a run that has not arrived is late. */
        const val LATE_MINUTES = 30L

        /** A newest run older than this proves nothing about today: it may be disconnected, or just unused. */
        const val OLD_MINUTES = 30 * 24 * 60L

        fun of(f: PathFacts): ConnectionPath {
            val source = f.source
            if (source != null && !source.worksOn(f.platform)) return path(PathCase.INCOMPATIBLE, LinkLook.BROKEN, LinkLook.OFF, PathAction.RUN_WITH_US)
            when (f.health) {
                PathHealth.UNSUPPORTED -> return path(PathCase.HEALTH_UNSUPPORTED, LinkLook.OFF, LinkLook.BROKEN, PathAction.RUN_WITH_US)
                PathHealth.MISSING -> return path(PathCase.HEALTH_MISSING, LinkLook.OFF, LinkLook.BROKEN, PathAction.INSTALL_HEALTH)
                PathHealth.OK -> Unit
            }
            if (f.permission == PathPermission.DENIED) {
                return path(PathCase.PERMISSION_DENIED, LinkLook.ASSUMED, LinkLook.BROKEN, PathAction.HEALTH_SETTINGS)
            }
            if (f.permission == PathPermission.NONE || !f.connected) return notConnected(f, source)
            if (f.permission == PathPermission.NO_DISTANCE) {
                return path(PathCase.PERMISSION_DISTANCE, LinkLook.ASSUMED, LinkLook.BROKEN, PathAction.GIVE_PERMISSION)
            }
            if (f.server == PathServer.REJECTED || f.server == PathServer.SESSION) {
                val first = when {
                    f.arrived != null || f.own?.afterConnect == true -> LinkLook.LIVE
                    f.own != null -> LinkLook.OK
                    else -> LinkLook.ASSUMED
                }
                return path(PathCase.ACCOUNT, first, LinkLook.BROKEN, PathAction.RECONNECT)
            }
            if (!f.read) return path(PathCase.CHECKING, LinkLook.ASSUMED, LinkLook.ASSUMED, PathAction.NONE)
            if (source == null) {
                // Nothing was found: an iPhone cannot tell that from «you said no».
                val health = if (f.permission == PathPermission.ASKED) LinkLook.ASSUMED else LinkLook.OK
                return path(PathCase.CHOOSE, LinkLook.OFF, health, PathAction.PICK)
            }
            if (isOld(f)) return path(PathCase.OLD, LinkLook.ASSUMED, LinkLook.OK, PathAction.NONE)
            return withRuns(f) ?: withoutRuns(f)
        }

        /** The newest run of the phone or the server is from long ago, and the person has not just said they ran. */
        private fun isOld(f: PathFacts): Boolean {
            if (f.ran) return false
            val ages = listOfNotNull(f.own?.minutes, f.arrived?.let { it.minutes ?: 0 })
            return ages.isNotEmpty() && ages.min() > OLD_MINUTES
        }

        /** Health comes first, whatever is or is not known about the app. */
        private fun notConnected(f: PathFacts, source: RunSource?): ConnectionPath {
            val permitted = f.permission != PathPermission.NONE
            // Permission is there and only the key is missing: asking for it failed.
            if (permitted) {
                when (f.server) {
                    PathServer.OFFLINE, PathServer.DOWN ->
                        return path(PathCase.CONNECT_FAILED, LinkLook.ASSUMED, LinkLook.BROKEN, PathAction.RETRY)
                    PathServer.REJECTED, PathServer.SESSION ->
                        return path(PathCase.ACCOUNT, LinkLook.ASSUMED, LinkLook.BROKEN, PathAction.RECONNECT)
                    PathServer.OK, null -> Unit
                }
            }
            if (source == null) return path(PathCase.CONNECT_HEALTH, LinkLook.OFF, LinkLook.OFF, PathAction.GIVE_PERMISSION)
            // An Apple Watch saves to Apple Health on its own.
            val automatic = source == RunSource.APPLE && f.platform == PathPlatform.IOS
            val first = if (f.claimed || automatic) LinkLook.ASSUMED else LinkLook.OFF
            return path(PathCase.STEP2, first, LinkLook.OFF, PathAction.GIVE_PERMISSION)
        }

        /** A run of the chosen app, on the phone or on the server; null = none anywhere. */
        private fun withRuns(f: PathFacts): ConnectionPath? {
            val own = f.own
            val arrived = f.arrived
            if (own?.noDistance == true) {
                return path(PathCase.RUN_WITHOUT_DISTANCE, LinkLook.BROKEN, LinkLook.OK, PathAction.STEPS)
            }
            if (own != null && own.afterConnect && (arrived == null || arrived.older)) {
                return when {
                    f.server == PathServer.OFFLINE -> stuck(PathCase.STUCK_OFFLINE)
                    f.server == PathServer.DOWN -> stuck(PathCase.STUCK_SERVER)
                    own.minutes > LATE_MINUTES -> stuck(PathCase.STUCK_UNKNOWN)
                    else -> path(PathCase.ON_THE_WAY, LinkLook.LIVE, LinkLook.OK, PathAction.NONE)
                }
            }
            // Whatever was there before, the run the person just did is not.
            if (f.ran && (arrived != null || own != null)) {
                return path(PathCase.RAN_NOT_SEEN, LinkLook.BROKEN, LinkLook.OK, PathAction.STEPS)
            }
            if (arrived != null) {
                return when {
                    !arrived.counts -> path(PathCase.ARRIVED_NOT_COUNTED, LinkLook.LIVE, LinkLook.LIVE, PathAction.NONE)
                    f.background == false -> path(PathCase.BACKGROUND_OFF, LinkLook.LIVE, LinkLook.LIVE, PathAction.GIVE_BACKGROUND)
                    else -> path(PathCase.ARRIVED, LinkLook.LIVE, LinkLook.LIVE, PathAction.NONE)
                }
            }
            return own?.let { path(PathCase.READY, LinkLook.OK, LinkLook.OK, PathAction.NONE) }
        }

        private fun withoutRuns(f: PathFacts): ConnectionPath {
            // An iPhone that sees nothing at all cannot tell «there is nothing» from «you said no».
            val unconfirmed = f.permission == PathPermission.ASKED && !f.others
            val health = if (unconfirmed) LinkLook.ASSUMED else LinkLook.OK
            val automatic = f.source == RunSource.APPLE && f.platform == PathPlatform.IOS
            return when {
                f.installed == false -> path(PathCase.APP_MISSING, LinkLook.BROKEN, LinkLook.OK, PathAction.CHANGE_SOURCE)
                f.distanceOnly -> path(PathCase.DISTANCE_ONLY, LinkLook.BROKEN, LinkLook.OK, PathAction.STEPS)
                f.ran -> path(PathCase.RAN_NOT_SEEN, LinkLook.BROKEN, health, PathAction.STEPS)
                // Added next to another one: this one's own step is still to do.
                !f.claimed && !automatic -> path(PathCase.STEP1, LinkLook.OFF, health, PathAction.OPEN_APP)
                unconfirmed -> path(PathCase.WAITING_UNCONFIRMED, LinkLook.ASSUMED, LinkLook.ASSUMED, PathAction.NONE)
                else -> path(PathCase.WAITING, LinkLook.ASSUMED, LinkLook.OK, PathAction.NONE)
            }
        }

        private fun stuck(case: PathCase) = path(case, LinkLook.LIVE, LinkLook.BROKEN, PathAction.RETRY)

        private fun path(case: PathCase, first: LinkLook, second: LinkLook, action: PathAction) = ConnectionPath(case, first, second, action)
    }
}
