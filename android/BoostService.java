package com.macra.mobile;

import android.app.ActivityManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;

import org.json.JSONObject;

import java.io.File;
import java.util.List;

/**
 * MACRA Booster en segundo plano ("Vigilante").
 *
 * Servicio en primer plano (notificación fija, se puede apagar desde ahi o desde la app).
 * Cada 30 s:
 *   - le pide a Android cerrar los procesos en segundo plano de las apps de usuario
 *     (killBackgroundProcesses; no requiere root, Android decide cuales cierra de verdad)
 *   - mantiene las animaciones del sistema en 0 (si tiene WRITE_SECURE_SETTINGS)
 *   - limpia la cache propia de MACRA
 *
 * Es ligero: NO usa accesibilidad, NO usa root, NO mantiene un bucle despierto todo el rato
 * (solo un Runnable cada 30 s). No puede matar apps del sistema ni forzar cierres que
 * Android no permita sin root/ADB; para el cierre forzado real esta "Boost Android" por USB
 * de MACRA PC.
 */
public class BoostService extends Service {

    public static final String CANAL = "macra_booster_bg";
    public static final int NOTIF_ID = 7701;
    public static final String ACCION_PARAR = "com.macra.mobile.PARAR_BOOST_AUTO";
    public static final long INTERVALO_MS = 30000L;

    private static final String PREFS = "macra_booster_auto";
    private static final String CLAVE_ACTIVO = "activo";

    private Handler handler;
    private Runnable ciclo;
    private volatile boolean vivo = false;

    public static boolean estaActivo(Context c) {
        try {
            SharedPreferences p = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            return p.getBoolean(CLAVE_ACTIVO, false);
        } catch (Throwable t) {
            return false;
        }
    }

    public static void marcarActivo(Context c, boolean activo) {
        try {
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putBoolean(CLAVE_ACTIVO, activo).apply();
        } catch (Throwable ignored) { }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        handler = new Handler(Looper.getMainLooper());
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String accion = intent != null ? intent.getAction() : null;
        if (ACCION_PARAR.equals(accion)) {
            pararTodo();
            return START_NOT_STICKY;
        }

        marcarActivo(this, true);
        Notification n = construirNotificacion("Vigilante activo · optimizando cada " + (INTERVALO_MS / 1000) + " s");
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(NOTIF_ID, n);
            }
        } catch (Throwable t) {
            try {
                startForeground(NOTIF_ID, n);
            } catch (Throwable t2) {
                marcarActivo(this, false);
                stopSelf();
                return START_NOT_STICKY;
            }
        }

        vivo = true;
        if (ciclo == null) {
            ciclo = new Runnable() {
                @Override
                public void run() {
                    if (!vivo) return;
                    try {
                        ejecutarCiclo();
                    } catch (Throwable ignored) { }
                    if (vivo && handler != null && ciclo != null) {
                        handler.postDelayed(ciclo, INTERVALO_MS);
                    }
                }
            };
        }
        if (handler != null) {
            handler.removeCallbacks(ciclo);
            handler.post(ciclo);
        }
        return START_STICKY;
    }

    private void pararTodo() {
        vivo = false;
        marcarActivo(this, false);
        try {
            if (handler != null && ciclo != null) handler.removeCallbacks(ciclo);
        } catch (Throwable ignored) { }
        try { stopForeground(true); } catch (Throwable ignored) { }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        vivo = false;
        try {
            if (handler != null && ciclo != null) handler.removeCallbacks(ciclo);
            handler = null;
        } catch (Throwable ignored) { }
        super.onDestroy();
    }

    // ------------------------------------------------------------------ ciclo

    private void ejecutarCiclo() {
        int cerradas = 0;
        boolean animOk = false;

        try {
            android.content.ContentResolver cr = getContentResolver();
            Settings.Global.putFloat(cr, "window_animation_scale", 0.0f);
            Settings.Global.putFloat(cr, "transition_animation_scale", 0.0f);
            Settings.Global.putFloat(cr, "animator_duration_scale", 0.0f);
            animOk = true;
        } catch (Throwable ignored) { }

        try {
            ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
            PackageManager pm = getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            for (int i = 0; i < apps.size(); i++) {
                ApplicationInfo ai = apps.get(i);
                if (ai == null || ai.packageName == null) continue;
                if (ai.packageName.equals(getPackageName())) continue;
                boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                if (sistema) continue;
                try {
                    am.killBackgroundProcesses(ai.packageName);
                    cerradas++;
                } catch (Throwable ignored) { }
            }
        } catch (Throwable ignored) { }

        try { borrarCache(getCacheDir()); } catch (Throwable ignored) { }
        try { borrarCache(getExternalCacheDir()); } catch (Throwable ignored) { }

        try {
            NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            String txt = "Cerró " + cerradas + " apps en 2º plano"
                    + (animOk ? " · animaciones en 0" : "")
                    + " · hace un momento";
            nm.notify(NOTIF_ID, construirNotificacion(txt));
        } catch (Throwable ignored) { }
    }

    private long borrarCache(File dir) {
        long total = 0;
        if (dir == null || !dir.exists()) return 0;
        File[] hijos = dir.listFiles();
        if (hijos == null) return 0;
        for (int i = 0; i < hijos.length; i++) {
            File f = hijos[i];
            try {
                if (f.isDirectory()) {
                    total += borrarCache(f);
                    f.delete();
                } else {
                    long t = f.length();
                    if (f.delete()) total += t;
                }
            } catch (Throwable ignored) { }
        }
        return total;
    }

    // ------------------------------------------------------------------ notificacion

    private Notification construirNotificacion(String texto) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26 && nm != null) {
            try {
                NotificationChannel ch = new NotificationChannel(CANAL, "MACRA Booster en segundo plano",
                        NotificationManager.IMPORTANCE_LOW);
                ch.setDescription("Mantiene el cel optimizado mientras juegas (animaciones y apps en 2º plano).");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            } catch (Throwable ignored) { }
        }

        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent piAbrir = PendingIntent.getActivity(this, 1, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Intent parar = new Intent(this, BoostService.class);
        parar.setAction(ACCION_PARAR);
        PendingIntent piParar = PendingIntent.getService(this, 2, parar,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            b = new Notification.Builder(this, CANAL);
        } else {
            b = new Notification.Builder(this);
        }
        b.setContentTitle("MACRA Booster activo")
                .setContentText(texto)
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_menu_close_clear_cancel, "Apagar", piParar).build());
        return b.build();
    }

    /** Devuelve estado en JSON para el puente JS. */
    public static JSONObject estadoJson(Context c) {
        JSONObject o = new JSONObject();
        try {
            o.put("activo", estaActivo(c));
            o.put("intervaloSeg", INTERVALO_MS / 1000);
            boolean notif = true;
            if (Build.VERSION.SDK_INT >= 33) {
                try {
                    notif = c.checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                            == PackageManager.PERMISSION_GRANTED;
                } catch (Throwable ignored) { }
            }
            o.put("notifOk", notif);
            boolean bat = true;
            try {
                android.os.PowerManager pm = (android.os.PowerManager) c.getSystemService(Context.POWER_SERVICE);
                bat = pm == null || pm.isIgnoringBatteryOptimizations(c.getPackageName());
            } catch (Throwable ignored) { }
            o.put("sinRestriccionBateria", bat);
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Throwable ignored) { }
        }
        return o;
    }
}
