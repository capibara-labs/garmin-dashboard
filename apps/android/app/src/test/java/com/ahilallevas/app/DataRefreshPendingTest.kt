package com.ahilallevas.app

import com.ahilallevas.app.sources.DataRefresh
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Android only: the connect screen is another activity, so the page behind it has no listener until it comes back. */
class DataRefreshPendingTest {
    @Test fun aChangeUnderAnotherScreenWaitsForThePage() {
        DataRefresh.listener = null
        DataRefresh.pending()
        assertTrue(DataRefresh.takePending())
        assertFalse(DataRefresh.takePending())
    }
}
