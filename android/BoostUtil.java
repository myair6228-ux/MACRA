package com.macra.mobile;

import android.app.ActivityManager;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.BatteryManager;
import android.os.Environment;
import android.os.StatFs;
import android.os.SystemClock;
import android.provider.Settings;

import org.json.JSONObject;

import java.io.File;
import java.util.List;

/**
 * Logica de BOOST y estado compartida por la actividad principal y el Panel flotante.
 * Sin root: le pide a Android cerrar procesos en segundo plano de apps de usuario,
 * apaga animaciones (si hay WRITE_SECURE_SETTINGS) y limpia la cache propia de MACRA.
 *
 * No puede matar apps del sistema ni forzar cierres que Android no permita sin ADB/root.
 */
public final class BoostUtil {

    private BoostUtil() { }

    public static long[] memoria(Context c) {
        long[] r = new long[]{0, 0};
        try {
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
            am.getMemoryInfo(mi);
            r[0] = mi.totalMem;
            r[1] = mi.availMem;
        } catch (Throwable ignored) { }
        return r;
    }

    public static JSONObject bateria(Context c) {
        JSONObject o = new JSONObject();
        try {
            Intent b = c.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (b != null) {
                int lvl = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int sc = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int temp = b.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
                int st = b.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                o.put("pct", (lvl >= 0 && sc > 0) ? Math.round(100f * lvl / sc) : -1);
                o.put("tempC", temp > 0 ? Math.round(temp / 10.0 * 10) / 10.0 : -1);
                o.put("cargando", st == BatteryManager.BATTERY_STATUS_CHARGING
                        || st == BatteryManager.BATTERY_STATUS_FULL);
            }
        } catch (Throwable ignored) { }
        return o;
    }

    public static JSONObject almacenamiento(Context c) {
        JSONObject o = new JSONObject();
        try {
            StatFs sf = new StatFs(Environment.getDataDirectory().getPath());
            long total = sf.getBlockCountLong() * sf.getBlockSizeLong();
            long libre = sf.getAvailableBlocksLong() * sf.getBlockSizeLong();
            o.put("totalGb", Math.round(total / 1073741824.0 * 10) / 10.0);
            o.put("libreGb", Math.round(libre / 1073741824.0 * 10) / 10.0);
            o.put("pct", total > 0 ? Math.round(100.0 * (total - libre) / total) : 0);
        } catch (Throwable ignored) { }
        return o;
    }

    /** Resumen en vivo para el panel flotante y la pestana Pro. */
    public static JSONObject estado(Context c) {
        JSONObject o = new JSONObject();
        try {
            long[] m = memoria(c);
            o.put("ramTotalMb", Math.round(m[0] / 1048576.0));
            o.put("ramLibreMb", Math.round(m[1] / 1048576.0));
            o.put("ramPct", m[0] > 0 ? Math.round(100.0 * (m[0] - m[1]) / m[0]) : 0);
            try { o.put("bateria", bateria(c)); } catch (Throwable ignored) { }
            try { o.put("almacenamiento", almacenamiento(c)); } catch (Throwable ignored) { }
        } catch (Throwable ignored) { }
        return o;
    }

    public static boolean ponerAnimaciones(Context c, float v) {
        try {
            ContentResolver cr = c.getContentResolver();
            Settings.Global.putFloat(cr, "window_animation_scale", v);
            Settings.Global.putFloat(cr, "transition_animation_scale", v);
            Settings.Global.putFloat(cr, "animator_duration_scale", v);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    public static boolean puedeEscribirAjustes(Context c) {
        try {
            ContentResolver cr = c.getContentResolver();
            float actual = Settings.Global.getFloat(cr, "window_animation_scale", 1.0f);
            Settings.Global.putFloat(cr, "window_animation_scale", actual);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    public static long borrarCache(Context c) {
        long liberado = 0;
        try { liberado += borrarDentro(c.getCacheDir()); } catch (Throwable ignored) { }
        try { liberado += borrarDentro(c.getExternalCacheDir()); } catch (Throwable ignored) { }
        return liberado;
    }

    private static long borrarDentro(File dir) {
        long total = 0;
        if (dir == null || !dir.exists()) return 0;
        File[] hijos = dir.listFiles();
        if (hijos == null) return 0;
        for (File f : hijos) {
            try {
                if (f.isDirectory()) {
                    total += borrarDentro(f);
                    f.delete();
                } else {
                    long t = f.length();
                    if (f.delete()) total += t;
                }
            } catch (Throwable ignored) { }
        }
        return total;
    }

    /**
     * BOOST completo. Devuelve JSON con lo medido antes/despues.
     * - Pide a Android cerrar procesos en 2do plano de apps de usuario (no toca sistema ni MACRA).
     * - Pone animaciones en 0 si hay WRITE_SECURE_SETTINGS.
     * - Limpia la cache propia de MACRA.
     * - Mide tiempo real y RAM liberada.
     */
    public static JSONObject boost(Context ctx) {
        JSONObject o = new JSONObject();
        long t0 = SystemClock.elapsedRealtime();
        try {
            Context c = ctx.getApplicationContext();
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            long[] antes = memoria(c);
            PackageManager pm = c.getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            int intentadas = 0;
            int sistemaSaltadas = 0;
            for (int i = 0; i < apps.size(); i++) {
                ApplicationInfo ai = apps.get(i);
                if (ai == null || ai.packageName == null) continue;
                if (ai.packageName.equals(c.getPackageName())) continue;
                boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                if (sistema) { sistemaSaltadas++; continue; }
                try {
                    am.killBackgroundProcesses(ai.packageName);
                    intentadas++;
                } catch (Throwable ignored) { }
            }
            boolean anim = ponerAnimaciones(c, 0.0f);
            long cache = borrarCache(c);
            try { Thread.sleep(450); } catch (Exception ignored) { }
            long[] desp = memoria(c);
            o.put("liberadoMb", Math.max(0, Math.round((desp[1] - antes[1]) / 1048576.0)));
            o.put("ramAntesPct", antes[0] > 0 ? Math.round(100.0 * (antes[0] - antes[1]) / antes[0]) : 0);
            o.put("ramDespuesPct", desp[0] > 0 ? Math.round(100.0 * (desp[0] - desp[1]) / desp[0]) : 0);
            o.put("ramLibreMb", Math.round(desp[1] / 1048576.0));
            o.put("appsCerradas", intentadas);
            o.put("appsSistema", sistemaSaltadas);
            o.put("animacionesOk", anim);
            o.put("cacheMb", Math.round(cache / 1048576.0 * 10) / 10.0);
            o.put("escrituraOk", anim || puedeEscribirAjustes(c));
            o.put("ms", SystemClock.elapsedRealtime() - t0);
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }
}
