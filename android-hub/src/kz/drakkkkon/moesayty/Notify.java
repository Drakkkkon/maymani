package kz.drakkkkon.moesayty;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Системное уведомление об обновлениях. Проверка дважды в сутки, ответ сервера обычно пустой: ничего не изменилось. */
final class Notify {
    private static final String CHANNEL = "versions";
    private static final int JOB = 2;

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("notify", Context.MODE_PRIVATE);
    }

    static boolean allowed(Context c) {
        return c.getSystemService(NotificationManager.class).areNotificationsEnabled();
    }

    static boolean on(Context c) {
        return prefs(c).getBoolean("on", true);
    }

    static String last(Context c) {
        return prefs(c).getString("last", "");
    }

    static void setOn(Context c, boolean on) {
        prefs(c).edit().putBoolean("on", on).apply();
        schedule(c);
    }

    /** Канал создаётся сразу, чтобы приложение было видно в настройках уведомлений телефона. */
    static void channel(Context c) {
        c.getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel(CHANNEL, "Новые версии", NotificationManager.IMPORTANCE_DEFAULT));
    }

    static void schedule(Context c) {
        JobScheduler jobs = c.getSystemService(JobScheduler.class);
        jobs.cancel(1); // прежняя ежечасная проверка версии 1.0.0
        if (!on(c)) {
            jobs.cancel(JOB);
            return;
        }
        // повторное планирование сбивало бы отсчёт времени
        if (jobs.getPendingJob(JOB) != null) return;
        jobs.schedule(new JobInfo.Builder(JOB, new ComponentName(c, CheckJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(12 * 60 * 60 * 1000L)
                .setPersisted(true)
                .build());
    }

    /** Не из главного потока. Сообщает один раз и только о том, что стоит на этом устройстве. */
    static synchronized void check(Context c) {
        SharedPreferences p = prefs(c);
        String stamp = new SimpleDateFormat("d MMMM, HH:mm", new Locale("ru")).format(new Date());
        try {
            Pointer.refresh(c);
            String names = String.join(", ", Pointer.waiting(c));
            if (!names.isEmpty() && on(c) && !names.equals(p.getString("told_names", ""))) show(c, "Есть обновления", names);
            p.edit().putString("told_names", names).putString("last", stamp).putBoolean("offline", false).apply();
        } catch (Exception e) {
            p.edit().putBoolean("offline", true).apply();
        }
    }

    static boolean offline(Context c) {
        return prefs(c).getBoolean("offline", false);
    }

    static void show(Context c, String title, String body) {
        channel(c);
        Intent open = new Intent(c, MainActivity.class).putExtra("page", "updates");
        c.getSystemService(NotificationManager.class).notify(1, new Notification.Builder(c, CHANNEL)
                .setSmallIcon(R.drawable.ic_notify)
                .setColor(0xFF2464B9)
                .setContentTitle(title)
                .setContentText(body)
                .setContentIntent(PendingIntent.getActivity(c, 1, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE))
                .setAutoCancel(true)
                .build());
    }
}
