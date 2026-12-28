package com.ahilallevas.app.sources

/** The watches the «Connect your watch» screen explains on Android; [pkg] = the watch's own app (null = none to open). */
enum class WatchBrand(val pkg: String?, val app: KnownApp?) {
    GARMIN("com.garmin.android.apps.connectmobile", KnownApp.GARMIN),
    SAMSUNG("com.sec.android.app.shealth", KnownApp.SAMSUNG),
    PIXEL("com.fitbit.FitbitMobile", KnownApp.GOOGLE_HEALTH),
    HUAWEI("com.huawei.health", KnownApp.HUAWEI),
    XIAOMI("com.xiaomi.wearable", KnownApp.XIAOMI),
    AMAZFIT("com.huami.watch.hmwatchmanager", KnownApp.ZEPP),
    POLAR("fi.polar.polarflow", KnownApp.POLAR),
    COROS("com.yf.smart.coros.dist", KnownApp.COROS),
    SUUNTO("com.stt.android.suunto", KnownApp.SUUNTO),
    APPLE(null, null),
    OTHER(null, null);

    /** An Apple Watch only pairs with an iPhone. */
    val canConnect: Boolean get() = this != APPLE
}

/** Before the permissions: which watch, and what to turn on in its own app. */
enum class SetupStage { BRANDS, GUIDE, PERMISSIONS }

data class SetupPosition(val step: Int, val total: Int)

/** Where the path watch → Health Connect → this app stands, from what was uploaded and what the test read sees in Health Connect. */
sealed class WatchVerdict {
    /** The test read has not answered yet. */
    data object Reading : WatchVerdict()
    /** A workout was uploaded: the whole path works. The apps it came from. */
    data class Arrived(val apps: List<String>) : WatchVerdict()
    /** Nothing uploaded yet, but Health Connect holds workouts of the watch's app and we can read them: both permissions work. */
    data class Seen(val apps: List<String>) : WatchVerdict()
    /** Health Connect holds workouts, but only of other known apps: the watch's own app is not saving there. */
    data class OtherApps(val apps: List<String>) : WatchVerdict()
    /** No workout of the last 30 days can be read. */
    data object Nothing : WatchVerdict()
}

object WatchSetup {
    /** Every Android watch has its own app that must write to Health Connect first. */
    fun afterPicking(brand: WatchBrand): SetupStage = SetupStage.GUIDE

    /** «Step n of m»: own app, permissions, test. */
    val permissionsPosition = SetupPosition(2, 3)
    val testPosition = SetupPosition(3, 3)

    /** Only a workout that arrived proves the whole path; granted permissions do not. */
    fun proven(origins: List<String>): Boolean = origins.isNotEmpty()

    /** An app nobody knows counts for the watch (a wrong «it is not saving» would send the person in circles). */
    fun verdict(brand: WatchBrand?, origins: List<String>, read: TestRead?): WatchVerdict {
        if (proven(origins)) return WatchVerdict.Arrived(origins)
        if (read == null) return WatchVerdict.Reading
        if (read.workouts == 0) return WatchVerdict.Nothing
        val wanted = brand?.app ?: return WatchVerdict.Seen(read.apps)
        val own = read.apps.filter { app -> ConnectModel.knownApp(app).let { it == null || it == wanted } }
        return if (own.isEmpty()) WatchVerdict.OtherApps(read.apps) else WatchVerdict.Seen(own)
    }

    /** Connecting again skips the watch's own steps only when we know which watch it is. */
    fun offerStage(reconnect: Boolean, brand: WatchBrand?): SetupStage =
        if (reconnect && brand != null) SetupStage.PERMISSIONS else SetupStage.BRANDS

    /** The connection is done: nothing left for the person to do. */
    fun done(verdict: WatchVerdict): Boolean = verdict is WatchVerdict.Arrived || verdict is WatchVerdict.Seen
}
