// Test only, never shipped: stands in for a watch app and saves a 25-minute walk in the emulator's Health Connect (see build.sh).
package t;
import android.app.Activity; import android.health.connect.*; import android.health.connect.datatypes.*; import android.os.*; import android.util.Log;
import java.time.*; import java.util.*;
public class Main extends Activity {
  public void onCreate(Bundle b) { super.onCreate(b);
    HealthConnectManager m = getSystemService(HealthConnectManager.class);
    if (getIntent().getBooleanExtra("clear", false)) {
      m.deleteRecords(ExerciseSessionRecord.class, new TimeInstantRangeFilter.Builder().setStartTime(Instant.EPOCH).setEndTime(Instant.now()).build(), getMainExecutor(), new OutcomeReceiver<Void, HealthConnectException>() {
        public void onResult(Void x) { Log.i("FAKEWATCH", "cleared"); finish(); }
        public void onError(HealthConnectException e) { Log.e("FAKEWATCH", "failed " + e); finish(); } });
      return;
    }
    long ago = getIntent().getIntExtra("minutes_ago", 60);
    Instant start = Instant.now().minusSeconds(ago * 60);
    ExerciseSessionRecord r = new ExerciseSessionRecord.Builder(new Metadata.Builder().build(), start, start.plusSeconds(1500), ExerciseSessionType.EXERCISE_SESSION_TYPE_WALKING).build();
    DistanceRecord d = new DistanceRecord.Builder(new Metadata.Builder().build(), start, start.plusSeconds(1500), android.health.connect.datatypes.units.Length.fromMeters(1800)).build();   // the app drops walks without a distance
    m.insertRecords(getIntent().getBooleanExtra("no_distance", false) ? List.of(r) : List.of(r, d), getMainExecutor(), new OutcomeReceiver<InsertRecordsResponse, HealthConnectException>() {
      public void onResult(InsertRecordsResponse x) { Log.i("FAKEWATCH", "saved"); finish(); }
      public void onError(HealthConnectException e) { Log.e("FAKEWATCH", "failed " + e); finish(); } });
  } }
