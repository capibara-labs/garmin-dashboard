package com.ahilallevas.app.sources

/** The watches the «Connect your watch» screen explains on Android; [pkg] = the watch's own app (null = none to open). */
enum class WatchBrand(val pkg: String?) {
    GARMIN("com.garmin.android.apps.connectmobile"),
    SAMSUNG("com.sec.android.app.shealth"),
    PIXEL("com.fitbit.FitbitMobile"),
    AMAZFIT("com.huami.watch.hmwatchmanager"),
    POLAR("fi.polar.polarflow"),
    COROS("com.yf.smart.coros.dist"),
    APPLE(null),
    OTHER(null);

    /** An Apple Watch only pairs with an iPhone. */
    val canConnect: Boolean get() = this != APPLE
}

/** Before the permissions: which watch, and what to turn on in its own app. */
enum class SetupStage { BRANDS, GUIDE, PERMISSIONS }

data class SetupPosition(val step: Int, val total: Int)

object WatchSetup {
    /** Every Android watch has its own app that must write to Health Connect first. */
    fun afterPicking(brand: WatchBrand): SetupStage = SetupStage.GUIDE

    /** «Step n of m»: own app, permissions, test. */
    val permissionsPosition = SetupPosition(2, 3)
    val testPosition = SetupPosition(3, 3)

    /** Only a workout that arrived proves the whole path; granted permissions do not. */
    fun proven(origins: List<String>): Boolean = origins.isNotEmpty()
}
