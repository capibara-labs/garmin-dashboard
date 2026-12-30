package com.ahilallevas.app.sources

/**
 * What the person runs with: a phone app (Adidas Running, Strava) or a watch. [pkg] = the app that saves the runs to
 * Health Connect (null = none to open). The constant names are stored as the person's choice: do not rename them.
 */
enum class RunSource(val pkg: String?, val app: KnownApp?) {
    ADIDAS("com.runtastic.android", KnownApp.ADIDAS),
    STRAVA("com.strava", KnownApp.STRAVA),
    APPLE(null, null),
    GARMIN("com.garmin.android.apps.connectmobile", KnownApp.GARMIN),
    SAMSUNG("com.sec.android.app.shealth", KnownApp.SAMSUNG),
    PIXEL("com.fitbit.FitbitMobile", KnownApp.GOOGLE_HEALTH),
    POLAR("fi.polar.polarflow", KnownApp.POLAR),
    COROS("com.yf.smart.coros.dist", KnownApp.COROS),
    AMAZFIT("com.huami.watch.hmwatchmanager", KnownApp.ZEPP),
    SUUNTO("com.stt.android.suunto", KnownApp.SUUNTO),
    XIAOMI("com.xiaomi.wearable", KnownApp.XIAOMI),
    HUAWEI("com.huawei.health", KnownApp.HUAWEI),
    OTHER(null, null);

    /** The name used by the shared table and the server. */
    val id: String get() = name.lowercase()

    /** A phone app: only its own package proves anything. */
    val isPhoneApp: Boolean get() = this == ADIDAS || this == STRAVA

    val isWatch: Boolean get() = !isPhoneApp

    /** Samsung Health and Apple Health only exist on their own maker's side. */
    fun worksOn(platform: PathPlatform): Boolean =
        !(this == APPLE && platform == PathPlatform.ANDROID) && !(this == SAMSUNG && platform == PathPlatform.IOS)

    /**
     * Whether a workout saved by [origin] is one of this source. A watch app may be renamed, so an unknown package counts
     * for a watch, but only when it is the [onlyWatch] of the tree (with two it proves neither); for Strava and adidas only
     * their own package does.
     */
    fun counts(origin: String, onlyWatch: Boolean = true): Boolean {
        val known = ConnectModel.knownApp(origin)
        if (isPhoneApp) return known == app
        if (known == KnownApp.STRAVA || known == KnownApp.ADIDAS) return false
        if (!onlyWatch) return app != null && known == app
        return app == null || known == null || known == app
    }

    companion object {
        /** The choices of «What do you run with?», in the order of the screen; the rest are folded under «Other watches». */
        val PHONE_APPS = listOf(ADIDAS, STRAVA)
        val MAIN_WATCHES = listOf(APPLE, GARMIN, SAMSUNG)
        val OTHER_WATCHES = listOf(PIXEL, POLAR, COROS, AMAZFIT, SUUNTO, XIAOMI, HUAWEI, OTHER)

        fun of(stored: String?): RunSource? = entries.find { it.name == stored }
    }
}
