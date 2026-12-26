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
import android.content.SharedPreferences;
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
import android.util.DisplayMetrics;
import android.view.Display;
import android.view.Window;
import android.view.WindowManager;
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

    private static final String PREFS_PRO = "macra_pro";
    private WebView web;
    private boolean pendientePanel = false;
    private boolean pendienteAbrirPro = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            Window w = getWindow();
            w.setStatusBarColor(Color.parseColor("#0b0d12"));
            w.setNavigationBarColor(Color.parseColor("#0b0d12"));
        } catch (Exception ignored) { }

        if (getIntent() != null && "pro".equals(getIntent().getStringExtra("abrir_tab"))) {
            pendienteAbrirPro = true;
        }

        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0b0d12"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                if (pendienteAbrirPro) {
                    pendienteAbrirPro = false;
                    irAPestana("pro");
                }
            }
        });
        web.addJavascriptInterface(new MacraBridge(), "MacraNative");
        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent != null && "pro".equals(intent.getStringExtra("abrir_tab"))) {
            irAPestana("pro");
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        // Si el usuario fue a conceder "Aparecer sobre otras apps", al volver ya se puede abrir el panel.
        if (pendientePanel) {
            pendientePanel = false;
            if (Build.VERSION.SDK_INT >= 23 && Settings.canDrawOverlays(this)) {
                try {
                    Intent i = new Intent(this, PanelService.class);
                    if (Build.VERSION.SDK_INT >= 26) startForegroundService(i); else startService(i);
                    PanelService.marcarActivo(this, true);
                } catch (Throwable ignored) { }
            }
            if (web != null) {
                web.post(new Runnable() {
                    public void run() {
                        try {
                            web.evaluateJavascript("window.MacraAcciones&&MacraAcciones.refrescarPro&&MacraAcciones.refrescarPro()", null);
                        } catch (Throwable ignored) { }
                    }
                });
            }
        }
    }

    private void irAPestana(final String tab) {
        if (web == null) return;
        web.post(new Runnable() {
            public void run() {
                try {
                    web.evaluateJavascript("window.MacraAcciones&&MacraAcciones.setTab('" + tab + "')", null);
                } catch (Throwable ignored) { }
            }
        });
    }

    private boolean autoPanelActivo() {
        try {
            return getSharedPreferences(PREFS_PRO, MODE_PRIVATE).getBoolean("autoPanel", false);
        } catch (Throwable t) {
            return false;
        }
    }

    private void iniciarPanelSiAuto() {
        try {
            if (!autoPanelActivo()) return;
            if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) return;
            if (PanelService.estaActivo(this)) return;
            Intent i = new Intent(this, PanelService.class);
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(i); else startService(i);
            PanelService.marcarActivo(this, true);
        } catch (Throwable ignored) { }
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
            return BoostUtil.boost(MainActivity.this).toString();
        }

        @JavascriptInterface
        public String restaurarAnimaciones() {
            JSONObject o = new JSONObject();
            try {
                // Regresa las animaciones a como estaban antes del boost (no siempre a 1.0).
                boolean ok = BoostUtil.restaurarAnimaciones(MainActivity.this);
                o.put("ok", ok);
                o.put("animaciones", Math.round(escalaAnimacion(0) * 100) / 100.0);
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Estado de "No molestar" (foco) y si MACRA tiene acceso a politicas de notificacion. */
        @JavascriptInterface
        public String estadoFoco() {
            return BoostUtil.focoEstado(MainActivity.this).toString();
        }

        /** Activa/restaura "No molestar" (solo si el usuario lo pide). */
        @JavascriptInterface
        public String setFoco(boolean activar) {
            return BoostUtil.foco(MainActivity.this, activar).toString();
        }

        @JavascriptInterface
        public void abrirPermisoFoco() {
            try {
                final Intent i = new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Throwable ignored) { }
                    }
                });
            } catch (Throwable ignored) { }
        }

        /** Abre Ajustes > Pantalla para que el usuario suba la tasa de actualizacion (tip del TikTok). */
        @JavascriptInterface
        public void abrirAjustesPantalla() {
            try {
                final Intent i = new Intent(Settings.ACTION_DISPLAY_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                runOnUiThread(new Runnable() {
                    public void run() {
                        try { startActivity(i); } catch (Throwable ignored) { }
                    }
                });
            } catch (Throwable ignored) { }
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
                        try { iniciarPanelSiAuto(); } catch (Throwable ignored) { }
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

        // ------------------------------------------------------------------
        // MACRA Pro (entrenamiento tactil, sensibilidad y boton de disparo)
        // ------------------------------------------------------------------

        @JavascriptInterface
        public String estadoPro() {
            JSONObject o = new JSONObject();
            try {
                DisplayMetrics dm = getResources().getDisplayMetrics();
                WindowManager wmgr = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
                Display disp = Build.VERSION.SDK_INT >= 30 ? getDisplay() : wmgr.getDefaultDisplay();
                float refresh = 60f;
                try { refresh = disp.getRefreshRate(); } catch (Throwable ignored) { }
                o.put("modelo", Build.MANUFACTURER + " " + Build.MODEL);
                o.put("android", Build.VERSION.RELEASE);
                o.put("sdk", Build.VERSION.SDK_INT);
                o.put("anchoPx", dm.widthPixels);
                o.put("altoPx", dm.heightPixels);
                o.put("densidad", dm.density);
                o.put("dpAncho", Math.round(dm.widthPixels / dm.density));
                o.put("dpAlto", Math.round(dm.heightPixels / dm.density));
                o.put("refrescoHz", Math.round(refresh * 10) / 10.0);
                // Datos para generar sensi y boton de disparo segun el dispositivo.
                try {
                    float xdpi = dm.xdpi > 0 ? dm.xdpi : dm.density * 160f;
                    float ydpi = dm.ydpi > 0 ? dm.ydpi : dm.density * 160f;
                    double pulg = Math.sqrt(Math.pow(dm.widthPixels / xdpi, 2) + Math.pow(dm.heightPixels / ydpi, 2));
                    o.put("pulgadas", Math.round(pulg * 100) / 100.0);
                    o.put("anchoDpReal", Math.round(dm.widthPixels / (xdpi / 160f)));
                } catch (Throwable ignored) { }
                try {
                    long[] mem = memoria();
                    o.put("ramTotalMb", Math.round(mem[0] / 1048576.0));
                } catch (Throwable ignored) { }
                try { o.put("nucleos", Runtime.getRuntime().availableProcessors()); } catch (Throwable ignored) { }
                try {
                    String soc = "";
                    if (Build.VERSION.SDK_INT >= 31) {
                        try { soc = Build.SOC_MODEL; } catch (Throwable ignored) { }
                    }
                    if (soc == null || soc.length() == 0 || "unknown".equalsIgnoreCase(soc)) soc = Build.HARDWARE;
                    o.put("soc", soc == null ? "" : soc);
                } catch (Throwable ignored) { }
                o.put("overlayPermiso", Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(MainActivity.this));
                o.put("panelActivo", PanelService.estaActivo(MainActivity.this));
                o.put("autoPanel", autoPanelActivo());
                try {
                    o.put("estado", BoostUtil.estado(MainActivity.this));
                } catch (Throwable ignored) { }
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String sesionesPro() {
            try {
                return getSharedPreferences(PREFS_PRO, MODE_PRIVATE).getString("sesiones", "[]");
            } catch (Throwable t) { return "[]"; }
        }

        @JavascriptInterface
        public String guardarSesionPro(String jsonSesion) {
            JSONArray arr = new JSONArray();
            try {
                SharedPreferences sp = getSharedPreferences(PREFS_PRO, MODE_PRIVATE);
                try { arr = new JSONArray(sp.getString("sesiones", "[]")); } catch (Throwable ignored) { arr = new JSONArray(); }
                try { arr.put(new JSONObject(jsonSesion)); } catch (Throwable ignored) { }
                while (arr.length() > 30) {
                    JSONArray nuevo = new JSONArray();
                    for (int i = 1; i < arr.length(); i++) { try { nuevo.put(arr.get(i)); } catch (Throwable ignored) { } }
                    arr = nuevo;
                }
                sp.edit().putString("sesiones", arr.toString()).apply();
            } catch (Throwable ignored) { }
            return arr.toString();
        }

        @JavascriptInterface
        public String limpiarSesionesPro() {
            try {
                getSharedPreferences(PREFS_PRO, MODE_PRIVATE).edit().putString("sesiones", "[]").apply();
            } catch (Throwable ignored) { }
            return "[]";
        }

        @JavascriptInterface
        public String cargarCfgPro() {
            try {
                return getSharedPreferences(PREFS_PRO, MODE_PRIVATE).getString("cfg", "{}");
            } catch (Throwable t) { return "{}"; }
        }

        @JavascriptInterface
        public void guardarCfgPro(String json) {
            try {
                getSharedPreferences(PREFS_PRO, MODE_PRIVATE).edit().putString("cfg", json).apply();
            } catch (Throwable ignored) { }
        }

        // ------------------------------------------------------------------
        // Panel flotante (PanelService)
        // ------------------------------------------------------------------

        @JavascriptInterface
        public String estadoPanel() {
            JSONObject o = new JSONObject();
            try {
                o.put("overlayPermiso", Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(MainActivity.this));
                o.put("activo", PanelService.estaActivo(MainActivity.this));
                o.put("autoPanel", autoPanelActivo());
                o.put("hud", PanelService.hudPreferido(MainActivity.this));
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String iniciarPanel() {
            JSONObject o = new JSONObject();
            try {
                if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(MainActivity.this)) {
                    pendientePanel = true;
                    o.put("ok", false);
                    o.put("necesitaPermiso", true);
                    final Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:" + getPackageName()));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    runOnUiThread(new Runnable() {
                        public void run() {
                            try { startActivity(i); } catch (Throwable t) {
                                try {
                                    startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION));
                                } catch (Throwable ignored) { }
                            }
                        }
                    });
                    return o.toString();
                }
                Intent i = new Intent(MainActivity.this, PanelService.class);
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(i); else startService(i);
                PanelService.marcarActivo(MainActivity.this, true);
                o.put("ok", true);
                o.put("activo", true);
                o.put("overlayPermiso", true);
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String detenerPanel() {
            JSONObject o = new JSONObject();
            try {
                try { stopService(new Intent(MainActivity.this, PanelService.class)); } catch (Throwable ignored) { }
                PanelService.marcarActivo(MainActivity.this, false);
                o.put("ok", true);
                o.put("activo", false);
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        @JavascriptInterface
        public String setAutoPanel(boolean activo) {
            try {
                getSharedPreferences(PREFS_PRO, MODE_PRIVATE).edit().putBoolean("autoPanel", activo).apply();
            } catch (Throwable ignored) { }
            return estadoPanel();
        }

        // ------------------------------------------------------------------
        // MACRA Gamer (v2.1.0): ahorro de bateria y mira flotante
        // ------------------------------------------------------------------

        /** Estado para la pestana Gamer: ahorro de bateria, panel, mira y refresco. */
        @JavascriptInterface
        public String estadoGamer() {
            JSONObject o = new JSONObject();
            try {
                o.put("ahorroBateria", BoostUtil.ahorroBateriaActivo(MainActivity.this));
                o.put("escrituraOk", BoostUtil.puedeEscribirAjustes(MainActivity.this));
                o.put("overlayPermiso", Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(MainActivity.this));
                o.put("panelActivo", PanelService.estaActivo(MainActivity.this));
                o.put("autoPanel", autoPanelActivo());
                o.put("hud", PanelService.hudPreferido(MainActivity.this));
                o.put("hudEstilo", PanelService.hudEstilo(MainActivity.this));
                o.put("hudColor", PanelService.hudColor(MainActivity.this));
                o.put("hudTam", PanelService.hudTam(MainActivity.this));
                o.put("hudOpac", PanelService.hudOpac(MainActivity.this));
                try {
                    WindowManager wg = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
                    if (wg != null && wg.getDefaultDisplay() != null) {
                        o.put("refrescoHz", Math.round(wg.getDefaultDisplay().getRefreshRate() * 10) / 10.0);
                    }
                } catch (Throwable ignored) { }
            } catch (Throwable e) {
                try { o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Apaga o vuelve a prender el ahorro de bateria de Android (solo baja rendimiento). */
        @JavascriptInterface
        public String setAhorroBateria(boolean activar) {
            return BoostUtil.setAhorroBateria(MainActivity.this, activar).toString();
        }

        /** Enciende/apaga la mira flotante; si se enciende y el panel no corre, lo enciende. */
        @JavascriptInterface
        public String setHud(boolean activo) {
            JSONObject o = new JSONObject();
            try {
                PanelService.guardarHud(MainActivity.this, activo);
                if (activo && !PanelService.estaActivo(MainActivity.this)) {
                    if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(MainActivity.this)) {
                        o.put("ok", false);
                        o.put("necesitaPermiso", true);
                        o.put("hud", false);
                        return o.toString();
                    }
                    Intent i = new Intent(MainActivity.this, PanelService.class);
                    if (Build.VERSION.SDK_INT >= 26) startForegroundService(i); else startService(i);
                    PanelService.marcarActivo(MainActivity.this, true);
                }
                o.put("ok", true);
                o.put("hud", activo);
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Cambia el estilo de la mira flotante (0..5: aro, punto, cruz, semi-cruz, chevron, aro+punto). */
        @JavascriptInterface
        public String setHudEstilo(int estilo) {
            JSONObject o = new JSONObject();
            try {
                PanelService.guardarHudEstilo(MainActivity.this, estilo);
                o.put("ok", true);
                o.put("hudEstilo", PanelService.hudEstilo(MainActivity.this));
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Color de la mira en RGB (0xRRGGBB). */
        @JavascriptInterface
        public String setHudColor(int rgb) {
            JSONObject o = new JSONObject();
            try {
                PanelService.guardarHudColor(MainActivity.this, 0xFF000000 | (rgb & 0x00FFFFFF));
                o.put("ok", true);
                o.put("hudColor", PanelService.hudColor(MainActivity.this));
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Tamano de la mira (60..160 %). */
        @JavascriptInterface
        public String setHudTam(int tam) {
            JSONObject o = new JSONObject();
            try {
                PanelService.guardarHudTam(MainActivity.this, tam);
                o.put("ok", true);
                o.put("hudTam", PanelService.hudTam(MainActivity.this));
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }

        /** Opacidad de la mira (30..100 %). */
        @JavascriptInterface
        public String setHudOpac(int opac) {
            JSONObject o = new JSONObject();
            try {
                PanelService.guardarHudOpac(MainActivity.this, opac);
                o.put("ok", true);
                o.put("hudOpac", PanelService.hudOpac(MainActivity.this));
            } catch (Throwable e) {
                try { o.put("ok", false); o.put("error", String.valueOf(e.getMessage())); } catch (Exception ignored) { }
            }
            return o.toString();
        }
    }
}
