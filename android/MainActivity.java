package com.macra.mobile;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AppOpsManager;
import android.app.usage.UsageStats;
import android.app.usage.UsageStatsManager;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.StatFs;
import android.provider.Settings;
import android.view.Window;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.util.List;
import java.util.Map;

/**
 * MACRA Mobile - Actividad principal (WebView + puente nativo).
 * Incluye: apps instaladas + uso, estado del telefono, desinstalador del sistema
 * y BOOSTER para juegos (cierra apps en segundo plano, limpia cache y ajusta animaciones).
 */
public class MainActivity extends Activity {

    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            Window w = getWindow();
            w.setStatusBarColor(Color.parseColor("#0b0d12"));
            w.setNavigationBarColor(Color.parseColor("#0b0d12"));
        } catch (Exception ignored) { }

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0b0d12"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new MacraBridge(), "MacraNative");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    // =========================================================================
    // Helpers de booster / ajustes
    // =========================================================================

    private static void leerMemoria(ActivityManager am) { /* placeholder */ }

    private long[] memoria() {
        long[] r = new long[]{0, 0};
        try {
            ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
            ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
            am.getMemoryInfo(mi);
            r[0] = mi.totalMem;
            r[1] = mi.availMem;
        } catch (Throwable ignored) { }
        return r;
    }

    private float escalaAnimacion(int cual) {
        try {
            ContentResolver cr = getContentResolver();
            String clave = cual == 0 ? "window_animation_scale"
                    : (cual == 1 ? "transition_animation_scale" : "animator_duration_scale");
            return Settings.Global.getFloat(cr, clave, 1.0f);
        } catch (Throwable t) {
            return 1.0f;
        }
    }

    /** Requiere WRITE_SECURE_SETTINGS (concedido por USB con: adb shell pm grant ...). */
    private boolean ponerAnimaciones(float v) {
        try {
            ContentResolver cr = getContentResolver();
            Settings.Global.putFloat(cr, "window_animation_scale", v);
            Settings.Global.putFloat(cr, "transition_animation_scale", v);
            Settings.Global.putFloat(cr, "animator_duration_scale", v);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private boolean puedeEscribirAjustes() {
        try {
            ContentResolver cr = getContentResolver();
            float actual = Settings.Global.getFloat(cr, "window_animation_scale", 1.0f);
            Settings.Global.putFloat(cr, "window_animation_scale", actual);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    private long borrarCache() {
        long liberado = 0;
        try {
            liberado += borrarDentro(getCacheDir());
        } catch (Throwable ignored) { }
        try {
            liberado += borrarDentro(getExternalCacheDir());
        } catch (Throwable ignored) { }
        return liberado;
    }

    private long borrarDentro(File dir) {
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

    // =========================================================================
    // Puente JS -> Android
    // =========================================================================
    private class MacraBridge {

        private boolean tienePermisoUso() {
            try {
                AppOpsManager aom = (AppOpsManager) getSystemService(Context.APP_OPS_SERVICE);
                int mode = aom.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS,
                        android.os.Process.myUid(), getPackageName());
                return mode == AppOpsManager.MODE_ALLOWED;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public String estado() {
            JSONObject o = new JSONObject();
            try {
                o.put("modelo", Build.MANUFACTURER + " " + Build.MODEL);
                o.put("android", Build.VERSION.RELEASE);
                o.put("sdk", Build.VERSION.SDK_INT);
                o.put("permisoUso", tienePermisoUso());

                ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
                am.getMemoryInfo(mi);
                o.put("ramTotalMb", Math.round(mi.totalMem / 1048576.0));
                o.put("ramLibreMb", Math.round(mi.availMem / 1048576.0));
                o.put("ramPct", mi.totalMem > 0 ? Math.round(100.0 * (mi.totalMem - mi.availMem) / mi.totalMem) : 0);

                StatFs sf = new StatFs(Environment.getDataDirectory().getPath());
                long total = sf.getBlockCountLong() * sf.getBlockSizeLong();
                long libre = sf.getAvailableBlocksLong() * sf.getBlockSizeLong();
                o.put("almacenamientoTotalGb", Math.round(total / 1073741824.0 * 10) / 10.0);
                o.put("almacenamientoLibreGb", Math.round(libre / 1073741824.0 * 10) / 10.0);
                o.put("almacenamientoPct", total > 0 ? Math.round(100.0 * (total - libre) / total) : 0);

                IntentFilter ifilter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
                Intent b = registerReceiver(null, ifilter);
                int level = -1, scale = 100, temp = -1, status = -1;
                if (b != null) {
                    level = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                    scale = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                    temp = b.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
                    status = b.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                }
                o.put("bateriaPct", level >= 0 && scale > 0 ? Math.round(100.0f * level / scale) : -1);
                o.put("bateriaTempC", temp > 0 ? Math.round(temp / 10.0 * 10) / 10.0 : -1);
                o.put("cargando", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL);

                o.put("appsTotal", getPackageManager().getInstalledApplications(0).size());
                try {
                    o.put("apkKb", Math.round(new File(getPackageCodePath()).length() / 1024.0));
                } catch (Throwable ignored) { o.put("apkKb", 0); }
            } catch (Exception e) {
                try { o.put("error", e.getMessage()); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String estadoBooster() {
            JSONObject o = new JSONObject();
            try {
                o.put("escrituraOk", puedeEscribirAjustes());
                o.put("animaciones", Math.round(escalaAnimacion(0) * 100) / 100.0);
                o.put("permisoUso", tienePermisoUso());
            } catch (Throwable e) {
                try { o.put("error", e.getMessage()); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String liberarMemoria() {
            try {
                String r = boost();
                return "Listo: " + r;
            } catch (Exception e) {
                return "No se pudo liberar memoria: " + e.getMessage();
            }
        }

        /** BOOST: cierra apps en segundo plano, borra cache propia y apaga animaciones. */
        @JavascriptInterface
        public String boost() {
            JSONObject o = new JSONObject();
            try {
                ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                long[] antes = memoria();
                PackageManager pm = getPackageManager();
                List<ApplicationInfo> apps = pm.getInstalledApplications(0);
                int intentadas = 0;
                int sistemaSaltadas = 0;
                for (int i = 0; i < apps.size(); i++) {
                    ApplicationInfo ai = apps.get(i);
                    if (ai.packageName.equals(getPackageName())) continue;
                    boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                            || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                    if (sistema) { sistemaSaltadas++; continue; }
                    try {
                        am.killBackgroundProcesses(ai.packageName);
                        intentadas++;
                    } catch (Throwable ignored) { }
                }
                boolean anim = ponerAnimaciones(0.0f);
                long cache = borrarCache();
                try { Thread.sleep(450); } catch (Exception ignored) { }
                long[] desp = memoria();
                o.put("liberadoMb", Math.max(0, Math.round((desp[1] - antes[1]) / 1048576.0)));
                o.put("ramAntesPct", antes[0] > 0 ? Math.round(100.0 * (antes[0] - antes[1]) / antes[0]) : 0);
                o.put("ramDespuesPct", desp[0] > 0 ? Math.round(100.0 * (desp[0] - desp[1]) / desp[0]) : 0);
                o.put("ramLibreMb", Math.round(desp[1] / 1048576.0));
                o.put("appsCerradas", intentadas);
                o.put("appsSistema", sistemaSaltadas);
                o.put("animacionesOk", anim);
                o.put("cacheMb", Math.round(cache / 1048576.0 * 10) / 10.0);
                o.put("escrituraOk", anim || puedeEscribirAjustes());
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String restaurarAnimaciones() {
            JSONObject o = new JSONObject();
            try {
                boolean ok = ponerAnimaciones(1.0f);
                o.put("ok", ok);
                o.put("animaciones", Math.round(escalaAnimacion(0) * 100) / 100.0);
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Lista apps con categoria JUEGO y con icono/lanzador. */
        @JavascriptInterface
        public String juegos() {
            JSONArray arr = new JSONArray();
            try {
                PackageManager pm = getPackageManager();
                List<ApplicationInfo> apps = pm.getInstalledApplications(0);
                for (int i = 0; i < apps.size(); i++) {
                    ApplicationInfo ai = apps.get(i);
                    if (ai.packageName.equals(getPackageName())) continue;
                    boolean esJuego = ai.category == ApplicationInfo.CATEGORY_GAME;
                    if (!esJuego) continue;
                    Intent li = pm.getLaunchIntentForPackage(ai.packageName);
                    if (li == null) continue;
                    long bytes = 0;
                    try { bytes = new File(ai.sourceDir).length(); } catch (Throwable ignored) { }
                    JSONObject o = new JSONObject();
                    o.put("paquete", ai.packageName);
                    o.put("nombre", pm.getApplicationLabel(ai).toString());
                    o.put("bytes", bytes);
                    arr.put(o);
                }
            } catch (Throwable e) {
                try {
                    JSONObject err = new JSONObject();
                    err.put("error", String.valueOf(e.getMessage()));
                    return err.toString();
                } catch (Exception ignored) { }
            }
            return arr.toString();
        }

        @JavascriptInterface
        public void abrirJuego(String paquete) {
            if (paquete == null || paquete.length() == 0) return;
            try {
                final Intent li = getPackageManager().getLaunchIntentForPackage(paquete);
                if (li == null) return;
                li.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(li); } catch (Exception ignored) { }
                    }
                });
            } catch (Throwable ignored) { }
        }

        /** Cierra una app concreta (solo apps de usuario). */
        @JavascriptInterface
        public String cerrarApp(String paquete) {
            if (paquete == null || paquete.length() == 0) return "no";
            if (paquete.equals(getPackageName())) return "no";
            try {
                ApplicationInfo ai = getPackageManager().getApplicationInfo(paquete, 0);
                boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                        || (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
                if (sistema) return "sistema";
                ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                am.killBackgroundProcesses(paquete);
                return "ok";
            } catch (Throwable e) {
                return "error";
            }
        }

        @JavascriptInterface
        public String listarApps() {
            JSONArray arr = new JSONArray();
            try {
                PackageManager pm = getPackageManager();
                UsageStatsManager usm = (UsageStatsManager) getSystemService(Context.USAGE_STATS_SERVICE);
                long ahora = System.currentTimeMillis();
                Map<String, UsageStats> stats = null;
                if (tienePermisoUso()) {
                    try {
                        stats = usm.queryAndAggregateUsageStats(ahora - 60L * 24 * 3600 * 1000, ahora);
                    } catch (Exception ignored) { }
                }
                List<ApplicationInfo> apps = pm.getInstalledApplications(0);
                for (int i = 0; i < apps.size(); i++) {
                    ApplicationInfo ai = apps.get(i);
                    if (ai.packageName.equals(getPackageName())) continue;
                    boolean sistema = (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0;
                    long bytes = 0;
                    try {
                        File f = new File(ai.sourceDir);
                        bytes = f.length();
                    } catch (Exception ignored) { }
                    long ultimo = 0;
                    if (stats != null) {
                        UsageStats u = stats.get(ai.packageName);
                        if (u != null) ultimo = u.getLastTimeUsed();
                    }
                    JSONObject o = new JSONObject();
                    o.put("paquete", ai.packageName);
                    o.put("nombre", pm.getApplicationLabel(ai).toString());
                    o.put("bytes", bytes);
                    o.put("ultimoUso", ultimo);
                    o.put("sistema", sistema);
                    arr.put(o);
                }
            } catch (Exception e) {
                try {
                    JSONObject err = new JSONObject();
                    err.put("error", e.getMessage());
                    return err.toString();
                } catch (Exception ignored) { }
            }
            return arr.toString();
        }

        @JavascriptInterface
        public void desinstalar(String paquete) {
            if (paquete == null || paquete.length() == 0) return;
            try {
                final Intent i = new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + paquete));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Exception ignored) { }
                    }
                });
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void abrirPermisoUso() {
            try {
                final Intent i = new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Exception ignored) { }
                    }
                });
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void abrirAjustesApps() {
            try {
                final Intent i = new Intent(Settings.ACTION_APPLICATION_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Exception ignored) { }
                    }
                });
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void abrirAjustesAlmacenamiento() {
            try {
                final Intent i = new Intent(Settings.ACTION_INTERNAL_STORAGE_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Exception ignored) { }
                    }
                });
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void abrirAjustesDesarrollador() {
            try {
                final Intent i = new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Exception ignored) { }
                    }
                });
            } catch (Exception ignored) { }
        }

        // ------------------------------------------------------------------
        // Booster en segundo plano ("Vigilante") + enlaces del creador
        // ------------------------------------------------------------------

        @JavascriptInterface
        public String estadoBoostAuto() {
            return BoostService.estadoJson(MainActivity.this).toString();
        }

        /** Enciende el vigilante: servicio en primer plano que optimiza cada 30 s. */
        @JavascriptInterface
        public String iniciarBoostAuto() {
            JSONObject o = new JSONObject();
            try {
                if (Build.VERSION.SDK_INT >= 33) {
                    try {
                        if (checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                                != PackageManager.PERMISSION_GRANTED) {
                            runOnUiThread(new Runnable() {
                                public void run() {
                                    try {
                                        requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 42);
                                    } catch (Throwable ignored) { }
                                }
                            });
                        }
                    } catch (Throwable ignored) { }
                }
                Intent i = new Intent(MainActivity.this, BoostService.class);
                if (Build.VERSION.SDK_INT >= 26) {
                    startForegroundService(i);
                } else {
                    startService(i);
                }
                BoostService.marcarActivo(MainActivity.this, true);
                o = BoostService.estadoJson(MainActivity.this);
                o.put("ok", true);
            } catch (Throwable e) {
                try {
                    o.put("ok", false);
                    o.put("activo", BoostService.estaActivo(MainActivity.this));
                    o.put("error", String.valueOf(e.getMessage()));
                } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String detenerBoostAuto() {
            JSONObject o = new JSONObject();
            try {
                try { stopService(new Intent(MainActivity.this, BoostService.class)); } catch (Throwable ignored) { }
                BoostService.marcarActivo(MainActivity.this, false);
                o = BoostService.estadoJson(MainActivity.this);
                o.put("ok", true);
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public void pedirSinRestriccionBateria() {
            try {
                final Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS);
                i.setData(Uri.parse("package:" + getPackageName()));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Throwable ignored) { }
                    }
                });
            } catch (Throwable ignored) { }
        }

        @JavascriptInterface
        public void abrirUrl(String url) {
            if (url == null) return;
            final String u = url.trim();
            if (!(u.startsWith("https://") || u.startsWith("http://"))) return;
            try {
                final Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(u));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Throwable ignored) { }
                    }
                });
            } catch (Throwable ignored) { }
        }
    }
}
