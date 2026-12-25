package com.macra.mobile;

import android.app.ActivityManager;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Environment;
import android.os.StatFs;
import android.os.SystemClock;
import android.provider.Settings;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Logica de BOOST y estado compartida por la actividad principal y el Panel flotante.
 * Sin root: le pide a Android cerrar procesos en segundo plano de apps de usuario,
 * apaga animaciones (si hay WRITE_SECURE_SETTINGS, guardando antes las que tenias para
 * restaurarlas tal cual) y limpia la cache propia de MACRA.
 *
 * v1.9.0: ya NO le pide cerrar a tu juego ni a la app que estas usando (solo a las que
 * de verdad estan en segundo plano), mide la RAM Plus/ZRAM y el tiempo real del boost.
 * No puede matar apps del sistema ni forzar cierres que Android no permita sin ADB/root.
 */
public final class BoostUtil {

    private static final String PREFS = "macra_boost";
    private static final String[] CLAVES_ANIM = {"window_animation_scale", "transition_animation_scale", "animator_duration_scale"};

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

    /** /proc/meminfo: {MemTotal, MemAvailable, SwapTotal, SwapFree} en KB (0 si no se puede). */
    private static long[] meminfo() {
        long[] r = new long[]{0, 0, 0, 0};
        BufferedReader br = null;
        try {
            br = new BufferedReader(new FileReader("/proc/meminfo"));
            String l;
            while ((l = br.readLine()) != null) {
                if (l.startsWith("MemTotal:")) r[0] = kb(l);
                else if (l.startsWith("MemAvailable:")) r[1] = kb(l);
                else if (l.startsWith("SwapTotal:")) r[2] = kb(l);
                else if (l.startsWith("SwapFree:")) r[3] = kb(l);
            }
        } catch (Throwable ignored) {
        } finally {
            try { if (br != null) br.close(); } catch (Throwable ignored) { }
        }
        return r;
    }

    private static long kb(String linea) {
        try {
            String[] p = linea.trim().split("\\s+");
            return Long.parseLong(p[1]);
        } catch (Throwable t) {
            return 0;
        }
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
            try {
                long[] mi = meminfo();
                long swapUsadoKb = Math.max(0, mi[2] - mi[3]);
                o.put("swapUsadoMb", Math.round(swapUsadoKb / 1024.0));
                o.put("swapTotalMb", Math.round(mi[2] / 1024.0));
                if (mi[1] > 0) o.put("ramDisponibleMb", Math.round(mi[1] / 1024.0));
            } catch (Throwable ignored) { }
            try { o.put("bateria", bateria(c)); } catch (Throwable ignored) { }
            try { o.put("almacenamiento", almacenamiento(c)); } catch (Throwable ignored) { }
        } catch (Throwable ignored) { }
        return o;
    }

    // ------------------------------------------------------------------ animaciones

    private static float leerAnim(ContentResolver cr, String clave) {
        try { return Settings.Global.getFloat(cr, clave, 1.0f); } catch (Throwable t) { return 1.0f; }
    }

    public static boolean ponerAnimaciones(Context c, float v) {
        try {
            ContentResolver cr = c.getContentResolver();
            for (String k : CLAVES_ANIM) Settings.Global.putFloat(cr, k, v);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    /** Guarda las animaciones que tenia el usuario antes de apagarlas (solo la primera vez). */
    private static void guardarAnimacionesPrevias(Context c) {
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            if (sp.getBoolean("anim_guardadas", false)) return;
            ContentResolver cr = c.getContentResolver();
            SharedPreferences.Editor e = sp.edit();
            for (String k : CLAVES_ANIM) e.putFloat("prev_" + k, leerAnim(cr, k));
            e.putBoolean("anim_guardadas", true).apply();
        } catch (Throwable ignored) { }
    }

    /** Regresa las animaciones a como estaban antes del boost (1.0 si no habia respaldo). */
    public static boolean restaurarAnimaciones(Context c) {
        try {
            SharedPreferences sp = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            boolean hay = sp.getBoolean("anim_guardadas", false);
            ContentResolver cr = c.getContentResolver();
            for (String k : CLAVES_ANIM) {
                float v = hay ? sp.getFloat("prev_" + k, 1.0f) : 1.0f;
                Settings.Global.putFloat(cr, k, v);
            }
            sp.edit().putBoolean("anim_guardadas", false).apply();
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    public static boolean puedeEscribirAjustes(Context c) {
        try {
            ContentResolver cr = c.getContentResolver();
            float actual = leerAnim(cr, CLAVES_ANIM[0]);
            Settings.Global.putFloat(cr, CLAVES_ANIM[0], actual);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    // ------------------------------------------------------------------ cache propia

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

    // ------------------------------------------------------------------ proteccion

    /**
     * Paquetes que NO se tocan: MACRA, el lanzador, el teclado, tu juego/app en primer plano
     * y todo lo visible (importancia <= IMPORTANCE_VISIBLE). Asi el boost no interrumpe
     * lo que estas usando.
     */
    private static Set<String> protegidos(Context c, ActivityManager am) {
        Set<String> prot = new HashSet<String>();
        try {
            prot.add(c.getPackageName());
            PackageManager pm = c.getPackageManager();
            try {
                Intent home = new Intent(Intent.ACTION_MAIN);
                home.addCategory(Intent.CATEGORY_HOME);
                ResolveInfo ri = pm.resolveActivity(home, PackageManager.MATCH_DEFAULT_ONLY);
                if (ri != null && ri.activityInfo != null && ri.activityInfo.packageName != null) {
                    prot.add(ri.activityInfo.packageName);
                }
            } catch (Throwable ignored) { }
            try {
                String ime = Settings.Secure.getString(c.getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
                if (ime != null && ime.contains("/")) prot.add(ime.substring(0, ime.indexOf('/')));
            } catch (Throwable ignored) { }
            try {
                List<ActivityManager.RunningAppProcessInfo> procs = am.getRunningAppProcesses();
                if (procs != null) {
                    for (ActivityManager.RunningAppProcessInfo p : procs) {
                        if (p == null || p.processName == null) continue;
                        if (p.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE) {
                            prot.add(p.processName);
                        }
                    }
                }
            } catch (Throwable ignored) { }
        } catch (Throwable ignored) { }
        return prot;
    }

    private static Set<String> procesosCorriendo(ActivityManager am) {
        Set<String> s = new HashSet<String>();
        try {
            List<ActivityManager.RunningAppProcessInfo> procs = am.getRunningAppProcesses();
            if (procs != null) for (ActivityManager.RunningAppProcessInfo p : procs) {
                if (p != null && p.processName != null) s.add(p.processName);
            }
        } catch (Throwable ignored) { }
        return s;
    }

    /**
     * BOOST completo. Devuelve JSON con lo medido antes/despues.
     * - Solo pide cerrar apps de usuario que estan en 2do plano (no toca tu juego/app visible).
     * - Guarda las animaciones actuales y las pone en 0 si hay WRITE_SECURE_SETTINGS.
     * - Limpia la cache propia de MACRA y suelta memoria de su propio proceso.
     * - Mide tiempo real, RAM liberada y RAM Plus (ZRAM/swap) usada.
     */
    public static JSONObject boost(Context ctx) {
        JSONObject o = new JSONObject();
        long t0 = SystemClock.elapsedRealtime();
        try {
            Context c = ctx.getApplicationContext();
            ActivityManager am = (ActivityManager) c.getSystemService(Context.ACTIVITY_SERVICE);
            long[] antes = memoria(c);
            long[] miAntes = meminfo();
            Set<String> prot = protegidos(c, am);
            Set<String> corriendo = procesosCorriendo(am);
            PackageManager pm = c.getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            int revisadas = 0;
            int intentadas = 0;
            int sistemaSaltadas = 0;
            int protegidas = 0;
            for (int i = 0; i < apps.size(); i++) {
                ApplicationInfo ai = apps.get(i);
                if (ai == null || ai.packageName == null) continue;
                if (ai.packageName.equals(c.getPackageName())) continue;
                boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                if (sistema) { sistemaSaltadas++; continue; }
                revisadas++;
                if (prot.contains(ai.packageName)) { protegidas++; continue; }
                try {
                    boolean corriendoAhora = corriendo.contains(ai.packageName);
                    am.killBackgroundProcesses(ai.packageName);
                    // Solo contamos como "cerrada" la que estaba corriendo en 2do plano;
                    // pedirle cerrar una que ni abierta esta no libera nada.
                    if (corriendoAhora) intentadas++;
                } catch (Throwable ignored) { }
            }
            // Animaciones: respaldo de las que tenias y luego 0.
            boolean anim = false;
            try {
                guardarAnimacionesPrevias(c);
                anim = ponerAnimaciones(c, 0.0f);
            } catch (Throwable ignored) { }
            long cache = borrarCache(c);
            // Soltar lo que MACRA tiene en su propio proceso.
            try { System.gc(); } catch (Throwable ignored) { }
            try { Thread.sleep(500); } catch (Exception ignored) { }
            long[] desp = memoria(c);
            long[] miDesp = meminfo();
            long swapAntesKb = Math.max(0, miAntes[2] - miAntes[3]);
            long swapDespKb = Math.max(0, miDesp[2] - miDesp[3]);
            o.put("liberadoMb", Math.max(0, Math.round((desp[1] - antes[1]) / 1048576.0)));
            o.put("ramAntesPct", antes[0] > 0 ? Math.round(100.0 * (antes[0] - antes[1]) / antes[0]) : 0);
            o.put("ramDespuesPct", desp[0] > 0 ? Math.round(100.0 * (desp[0] - desp[1]) / desp[0]) : 0);
            o.put("ramLibreMb", Math.round(desp[1] / 1048576.0));
            o.put("ramLibreAntesMb", Math.round(antes[1] / 1048576.0));
            o.put("appsCerradas", intentadas);
            o.put("appsRevisadas", revisadas);
            o.put("appsProtegidas", protegidas);
            o.put("appsSistema", sistemaSaltadas);
            o.put("swapAntesMb", Math.round(swapAntesKb / 1024.0));
            o.put("swapDespuesMb", Math.round(swapDespKb / 1024.0));
            o.put("animacionesOk", anim);
            o.put("animacionesPrevias", anim);
            o.put("cacheMb", Math.round(cache / 1048576.0 * 10) / 10.0);
            o.put("escrituraOk", anim || puedeEscribirAjustes(c));
            o.put("ms", SystemClock.elapsedRealtime() - t0);
        } catch (Throwable e) {
            try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
        }
        return o;
    }
}
