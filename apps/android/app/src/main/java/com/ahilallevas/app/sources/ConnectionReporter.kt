package com.ahilallevas.app.sources

import android.content.Context
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.ahilallevas.app.AlmacenSesion
import com.ahilallevas.app.ApiApp
import com.ahilallevas.app.BuildConfig
import com.ahilallevas.app.TransporteHttp
import com.ahilallevas.app.Urls
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit

/** The phone side of the report: nothing here blocks the screen or ever throws at it. */
object ConnectionReporter {
    private const val WORK = "connection_report"
    private val DAILY = Duration.ofHours(24)
    private val lock = Mutex()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private fun sender(c: Context): ReportSender? {
        val session = AlmacenSesion(c).leer() ?: return null
        val api = ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), session))
        return ReportSender(PathReader.store(c), { api.reportConnection(it, PrefsSyncStore(c).connectionKey) })
    }

    /** Sends where [state] stands and keeps what the server says it has. A change that cannot be sent waits in the queue. */
    suspend fun send(context: Context, state: PhoneState, reason: ReportReason): ReportReply = withContext(Dispatchers.IO) {
        val c = context.applicationContext
        lock.withLock {
            val store = PathReader.store(c)
            val path = ConnectionPath.of(PathGatherer.facts(state))
            if (state.source != null && store.timeline.lastOrNull()?.second != path.case.id) {
                store.timeline = store.timeline + (state.now to path.case.id)
            }
            val sender = sender(c) ?: return@withLock ReportReply.NoSession
            val device = ReportDevice(
                BuildConfig.VERSION_NAME, "Android ${Build.VERSION.RELEASE}", Build.VERSION.SDK_INT,
                Build.MANUFACTURER.orEmpty(), Build.MODEL.orEmpty(),
            )
            val account = ReportSender.generation
            val body = ReportBody.build(device, state, path, reason, store.timeline, PrefsSyncStore(c).lastError)
            val reply = sender.send(body, keep = reason != ReportReason.OPEN)
            if (account == ReportSender.generation) {
                if (reply is ReportReply.Sent) state.source?.let { store.setLlegada(it, reply.llegada) }
                if (store.queue.isNotEmpty()) enqueue(c)
            }
            reply
        }
    }

    /** What makes two reports the same one. */
    fun signature(source: RunSource?, path: ConnectionPath): String = "${source?.id}:${path.case.id}:${path.first}:${path.second}"

    /** Once a day, on opening the app, when the path of the chosen app or watch is not fine. */
    fun onAppOpen(context: Context) {
        val c = context.applicationContext
        val store = PathReader.store(c)
        if (store.queue.isNotEmpty()) enqueue(c)
        val source = store.source ?: return
        val last = store.dailyAt
        if (last != null && Duration.between(last, Instant.now()) < DAILY) return
        scope.launch {
            try {
                val granted = PathReader.granted(c)
                val read = PathReader.testRead(c, granted, source)
                val state = PathReader.state(c, granted, read, answer = null, serverAnswered = false)
                if (ConnectionPath.of(PathGatherer.facts(state)).case.isGood) return@launch
                if (send(c, state, ReportReason.OPEN) is ReportReply.Sent) store.dailyAt = Instant.now()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // a report is never worth a crash
            }
        }
    }

    private fun enqueue(c: Context) {
        WorkManager.getInstance(c).enqueueUniqueWork(
            WORK, ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<ConnectionReportWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 60, TimeUnit.SECONDS).build(),
        )
    }

    /** Sign out: what this account remembered, and what was waiting to be sent, is gone. */
    fun clearAccount(context: Context) {
        val c = context.applicationContext
        ReportSender.generation++
        PathReader.store(c).clearAccount()
        WorkManager.getInstance(c).cancelUniqueWork(WORK)
    }

    internal suspend fun flush(c: Context): Boolean = lock.withLock { sender(c)?.flush() ?: true }
}

/** Sends the reports that waited for a connection. */
class ConnectionReportWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        if (ConnectionReporter.flush(applicationContext) || runAttemptCount >= MAX_TRIES) Result.success() else Result.retry()
    }

    private companion object {
        const val MAX_TRIES = 6   // the next opening of the app tries again
    }
}
