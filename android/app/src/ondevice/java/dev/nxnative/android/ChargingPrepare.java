package dev.nxnative.android;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.IBinder;
import android.util.Log;

/**
 * Goes on with a preparation that the daily limit of Android 15+ for background work stopped (PackService.onTimeout, or a start it refused), while the phone charges. The limit is
 * the foreground service's; a job has none while charging, but Android may stop it at any time. PackService then pauses the preparation as for the limit, and a fresh job goes on
 * from what was kept. Its process is PackService's (:pack), which it only binds: a job may not start a service.
 */
public final class ChargingPrepare extends JobService implements ServiceConnection {
    private static final long GAP_MS = 60_000;   // the service before it has ended by then (PackService.requestStop: 20 s at most)

    private JobParameters params;
    private Context app;

    static void schedule(Context c) { schedule(c, 1); }

    private static void schedule(Context c, int id) {
        JobInfo job = new JobInfo.Builder(id, new ComponentName(c, ChargingPrepare.class)).setRequiresCharging(true).setMinimumLatency(GAP_MS).build();
        if (c.getSystemService(JobScheduler.class).schedule(job) != JobScheduler.RESULT_SUCCESS) Log.w("nxpack", "the charging job was not accepted");
    }

    @Override public boolean onStartJob(JobParameters p) {
        params = p;
        app = getApplicationContext();   // (the service stays bound until it has stopped cleanly, also after this job's end)
        return app.bindService(new Intent(app, PackService.class), this, BIND_AUTO_CREATE);
    }

    @Override public void onServiceConnected(ComponentName name, IBinder binder) {
        if (!PackService.goOnInJob(this::ended)) ended();
    }

    @Override public void onServiceDisconnected(ComponentName name) {}

    private void ended() {
        app.unbindService(this);
        if (params != null) jobFinished(params, false);
        params = null;
    }

    @Override public boolean onStopJob(JobParameters p) {
        params = null;
        if (PackService.stopInJob()) schedule(app, 3 - p.getJobId());   // (the other number: this one is still being stopped. Not the system's own retry, whose wait doubles)
        return false;
    }
}
