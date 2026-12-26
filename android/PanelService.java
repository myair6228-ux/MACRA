package com.macra.mobile;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.view.animation.DecelerateInterpolator;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * MACRA Panel de juego flotante (estilo Game Assistant de OPPO Reno 6 / Game Space).
 *
 * - Pestana "⚡" SIEMPRE pegada al borde DERECHO de la pantalla (estilo OPPO Reno 6 Lite),
 *   se desliza solo en vertical por ese borde. Requiere permiso de
 *   "Aparecer sobre otras apps" / SYSTEM_ALERT_WINDOW, que el usuario concede a mano.
 * - Al tocarla se abre un panel lateral que entra desde la derecha, con: RAM/bateria/
 *   temperatura/ahorro de bateria en vivo, BOOST inmediato (misma logica que el booster de
 *   la app), acceso al entrenamiento Pro (sensibilidad y boton de disparo), mira opcional
 *   (aro / punto / cruz, HUD no tocable) y cerrar el panel.
 * - Es un panel legitimo de rendimiento: NO lee toques dentro de juegos, NO inyecta gestos,
 *   NO modifica ajustes del juego ni usa accesibilidad/root.
 */
public class PanelService extends Service {

    public static final String CANAL = "macra_panel_juego";
    public static final int NOTIF_ID = 7702;
    public static final String ACCION_PARAR = "com.macra.mobile.PARAR_PANEL_JUEGO";

    private static final String PREFS = "macra_panel_flotante";
    private static final String CLAVE_ACTIVO = "activo";
    private static final String CLAVE_HUD = "hud";
    private static final String CLAVE_HUD_ESTILO = "hud_estilo";
    private static final String CLAVE_HUD_COLOR = "hud_color";
    private static final String CLAVE_HUD_TAM = "hud_tam";
    private static final String CLAVE_HUD_OPAC = "hud_opac";
    private static final String CLAVE_LADO = "lado_derecha";
    private static final String CLAVE_Y = "pestana_y";

    private WindowManager wm;
    private Handler h;
    private View pestana;
    private EntrenoOverlay entreno;
    private String juegoSensi = null;
    private LinearLayout panel;
    private View hud;
    private WindowManager.LayoutParams lpPestana;
    private WindowManager.LayoutParams lpPanel;
    private boolean panelAbierto = false;
    private boolean hudActivo = false;
    /** La pestana y el panel SIEMPRE van pegados al borde derecho (estilo OPPO Reno 6 Lite). */
    private final boolean ladoDerecha = true;
    private int hudEstiloActual = 0;
    private String hudFirmaActual = "";
    private volatile boolean vivo = false;
    private TextView txtStats;
    private TextView txtRes;
    private TextView btnBoost;
    private TextView btnHud;
    private Runnable tick;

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

    public static boolean hudPreferido(Context c) {
        try {
            return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(CLAVE_HUD, false);
        } catch (Throwable t) {
            return false;
        }
    }

    public static void guardarHud(Context c, boolean activo) {
        try {
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putBoolean(CLAVE_HUD, activo).apply();
        } catch (Throwable ignored) { }
    }

    /** Mira (Crosshair Studio MACRA): estilo 0 aro+marcas, 1 punto, 2 cruz, 3 semi-cruz, 4 chevron, 5 aro+punto. */
    public static final int HUD_ESTILOS = 6;

    public static int hudEstilo(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_ESTILO, 0);
            return v < 0 ? 0 : (Math.min(v, HUD_ESTILOS - 1));
        } catch (Throwable t) {
            return 0;
        }
    }

    public static void guardarHudEstilo(Context c, int estilo) {
        try {
            int v = estilo < 0 ? 0 : Math.min(estilo, HUD_ESTILOS - 1);
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_ESTILO, v).apply();
        } catch (Throwable ignored) { }
    }

    /** Color de la mira (ARGB). Por defecto cian MACRA. */
    public static int hudColor(Context c) {
        try {
            return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_COLOR, 0xFF2FD8FF);
        } catch (Throwable t) {
            return 0xFF2FD8FF;
        }
    }

    public static void guardarHudColor(Context c, int color) {
        try {
            int rgb = color & 0x00FFFFFF;
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_COLOR, 0xFF000000 | rgb).apply();
        } catch (Throwable ignored) { }
    }

    /** Tamano de la mira en porcentaje (60 a 160). */
    public static int hudTam(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_TAM, 100);
            return Math.max(60, Math.min(160, v));
        } catch (Throwable t) {
            return 100;
        }
    }

    public static void guardarHudTam(Context c, int tam) {
        try {
            int v = Math.max(60, Math.min(160, tam));
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_TAM, v).apply();
        } catch (Throwable ignored) { }
    }

    /** Opacidad de la mira en porcentaje (30 a 100). */
    public static int hudOpac(Context c) {
        try {
            int v = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(CLAVE_HUD_OPAC, 90);
            return Math.max(30, Math.min(100, v));
        } catch (Throwable t) {
            return 90;
        }
    }

    public static void guardarHudOpac(Context c, int opac) {
        try {
            int v = Math.max(30, Math.min(100, opac));
            c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                    .edit().putInt(CLAVE_HUD_OPAC, v).apply();
        } catch (Throwable ignored) { }
    }

    private static String firmaHud(Context c) {
        return hudEstilo(c) + "|" + hudColor(c) + "|" + hudTam(c) + "|" + hudOpac(c);
    }

    private int dp(float v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
    }

    /** Tamano real de la pantalla ahora mismo (cambia al girar; no depende de las metricas viejas del servicio). */
    private int[] pantalla() {
        int[] r = new int[2];
        try {
            if (wm != null) {
                if (Build.VERSION.SDK_INT >= 30) {
                    Rect b = wm.getCurrentWindowMetrics().getBounds();
                    if (b.width() > 0 && b.height() > 0) {
                        r[0] = b.width();
                        r[1] = b.height();
                        return r;
                    }
                } else if (wm.getDefaultDisplay() != null) {
                    DisplayMetrics m = new DisplayMetrics();
                    wm.getDefaultDisplay().getRealMetrics(m);
                    if (m.widthPixels > 0 && m.heightPixels > 0) {
                        r[0] = m.widthPixels;
                        r[1] = m.heightPixels;
                        return r;
                    }
                }
            }
        } catch (Throwable ignored) { }
        DisplayMetrics m = getResources().getDisplayMetrics();
        r[0] = m.widthPixels;
        r[1] = m.heightPixels;
        return r;
    }

    @Override
    public void onConfigurationChanged(Configuration nueva) {
        super.onConfigurationChanged(nueva);
        if (pestana == null || lpPestana == null || wm == null) return;
        try {
            int[] s = pantalla();
            int w = lpPestana.width, hh = lpPestana.height;
            lpPestana.x = ladoDerecha ? Math.max(0, s[0] - w) : 0;
            lpPestana.y = Math.max(dp(44), Math.min(Math.max(dp(44), s[1] - hh - dp(28)), lpPestana.y));
            wm.updateViewLayout(pestana, lpPestana);
            if (panelAbierto) {
                if (entreno != null) {
                    try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
                    entreno = null;
                }
                quitarPanel();
            }
        } catch (Throwable ignored) { }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        h = new Handler(Looper.getMainLooper());
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACCION_PARAR.equals(intent.getAction())) {
            pararTodo();
            return START_NOT_STICKY;
        }
        Notification n = construirNotificacion();
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(NOTIF_ID, n);
            }
        } catch (Throwable t) {
            try { startForeground(NOTIF_ID, n); } catch (Throwable t2) {
                marcarActivo(this, false);
                stopSelf();
                return START_NOT_STICKY;
            }
        }

        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            Toast.makeText(this, "Falta el permiso «Aparecer sobre otras apps» para el panel flotante", Toast.LENGTH_LONG).show();
            marcarActivo(this, false);
            try { stopForeground(true); } catch (Throwable ignored) { }
            stopSelf();
            return START_NOT_STICKY;
        }

        marcarActivo(this, true);
        vivo = true;
        if (pestana == null) {
            try {
                crearPestana();
            } catch (Throwable t) {
                Toast.makeText(this, "No se pudo mostrar el panel flotante: " + t.getMessage(), Toast.LENGTH_LONG).show();
                pararTodo();
                return START_NOT_STICKY;
            }
        }
        if (hudPreferido(this) && hud == null) {
            try { mostrarHud(); } catch (Throwable ignored) { }
        }
        iniciarTick();
        return START_NOT_STICKY;
    }

    private void pararTodo() {
        vivo = false;
        quitarPanel();
        quitarHud(false);
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        try {
            if (pestana != null && wm != null) wm.removeView(pestana);
        } catch (Throwable ignored) { }
        pestana = null;
        marcarActivo(this, false);
        try { stopForeground(true); } catch (Throwable ignored) { }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        vivo = false;
        quitarPanel();
        quitarHud(false);
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        try {
            if (pestana != null && wm != null) wm.removeView(pestana);
        } catch (Throwable ignored) { }
        pestana = null;
        marcarActivo(this, false);
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        super.onDestroy();
    }

    // ------------------------------------------------------------------ pestana lateral

    private void guardarPosicion() {
        try {
            int y = lpPestana != null ? lpPestana.y : -1;
            getSharedPreferences(PREFS, MODE_PRIVATE).edit()
                    .putBoolean(CLAVE_LADO, true)
                    .putInt(CLAVE_Y, y)
                    .apply();
        } catch (Throwable ignored) { }
    }

    /**
     * Pestana estilo Game Assistant de OPPO Reno 6 Lite: una lengueta vertical pegada al
     * borde DERECHO de la pantalla. Se arrastra solo por ese borde (vertical) y tocarla
     * abre/cierra el panel lateral, que entra desde la derecha.
     */
    private void crearPestana() {
        final int[] pant = pantalla();
        final int w = dp(32);
        final int hh = dp(102);
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        int yGuardado = prefs.getInt(CLAVE_Y, -1);
        int minY = dp(44);
        int maxY = Math.max(minY, pant[1] - hh - dp(28));
        int yIni = yGuardado >= 0 ? yGuardado : (int) (pant[1] * 0.36f);
        yIni = Math.max(minY, Math.min(maxY, yIni));

        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);
        caja.setGravity(Gravity.CENTER);
        caja.setPadding(0, dp(8), 0, dp(8));
        caja.setElevation(dp(8));
        GradientDrawable fondo = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0xFF2FD8FF, 0xFF2F6BFF, 0xFF6D5BFF});
        fondo.setCornerRadius(dp(16));
        fondo.setStroke(dp(1), 0xCCFFFFFF);
        caja.setBackground(fondo);

        TextView rayo = new TextView(this);
        rayo.setText("⚡");
        rayo.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        rayo.setTextColor(Color.WHITE);
        rayo.setGravity(Gravity.CENTER);
        rayo.setTypeface(Typeface.DEFAULT_BOLD);
        rayo.setIncludeFontPadding(false);
        caja.addView(rayo, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        TextView marca = new TextView(this);
        marca.setText("M\nA\nC\nR\nA");
        marca.setTextSize(TypedValue.COMPLEX_UNIT_SP, 6.5f);
        marca.setTextColor(0xF2FFFFFF);
        marca.setGravity(Gravity.CENTER);
        marca.setTypeface(Typeface.DEFAULT_BOLD);
        marca.setIncludeFontPadding(false);
        marca.setLineSpacing(0, 0.92f);
        caja.addView(marca, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        lpPestana = new WindowManager.LayoutParams(
                w, hh,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lpPestana.gravity = Gravity.TOP | Gravity.START;
        lpPestana.x = ladoDerecha ? Math.max(0, pant[0] - w) : 0;
        lpPestana.y = yIni;

        caja.setOnTouchListener(new View.OnTouchListener() {
            private float downX, downY;
            private int iniX, iniY;
            private boolean movio;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        downX = e.getRawX();
                        downY = e.getRawY();
                        iniX = lpPestana.x;
                        iniY = lpPestana.y;
                        movio = false;
                        return true;
                    case MotionEvent.ACTION_MOVE: {
                        float dx = e.getRawX() - downX;
                        float dy = e.getRawY() - downY;
                        if (Math.abs(dx) > dp(5) || Math.abs(dy) > dp(5)) movio = true;
                        if (movio) {
                            int[] m = pantalla();
                            int minY = dp(44);
                            int maxY = Math.max(minY, m[1] - hh - dp(28));
                            lpPestana.y = Math.max(minY, Math.min(maxY, iniY + (int) dy));
                            lpPestana.x = Math.max(0, m[0] - w);
                            try { wm.updateViewLayout(v, lpPestana); } catch (Throwable ignored) { }
                        }
                        return true;
                    }
                    case MotionEvent.ACTION_UP:
                        if (!movio) {
                            alternarPanel();
                        } else {
                            guardarPosicion();
                            if (panelAbierto) quitarPanel();
                        }
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        return true;
                }
                return false;
            }
        });

        wm.addView(caja, lpPestana);
        pestana = caja;
    }

    private void alternarPanel() {
        if (panelAbierto) quitarPanel();
        else mostrarPanel();
    }

    private void quitarPanel() {
        if (entreno != null) {
            try { entreno.cerrarSilencioso(); } catch (Throwable ignored) { }
            entreno = null;
        }
        final View p = panel;
        panel = null;
        txtStats = null;
        txtRes = null;
        btnBoost = null;
        btnHud = null;
        panelAbierto = false;
        if (p == null || wm == null) return;
        try {
            float destino = ladoDerecha ? p.getWidth() : -p.getWidth();
            if (destino == 0f) {
                wm.removeView(p);
                return;
            }
            p.animate().translationX(destino).setDuration(170).withEndAction(new Runnable() {
                @Override
                public void run() {
                    try { wm.removeView(p); } catch (Throwable ignored) { }
                }
            }).start();
        } catch (Throwable t) {
            try { wm.removeView(p); } catch (Throwable ignored) { }
        }
    }

    // ------------------------------------------------------------------ HUD (punto de mira)

    private void mostrarHud() {
        if (hud != null || wm == null) return;
        hudEstiloActual = hudEstilo(this);
        hudFirmaActual = firmaHud(this);
        CrosshairView c = new CrosshairView(this, hudEstiloActual, hudColor(this), hudTam(this), hudOpac(this));
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                dp(64), dp(64),
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
                        | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.CENTER;
        try {
            wm.addView(c, lp);
            hud = c;
            hudActivo = true;
            guardarHud(this, true);
        } catch (Throwable ignored) { }
        actualizarBtnHud();
    }

    /** Quita la mira de la pantalla. Si guardarPref=false (apagar el panel, cambiar de estilo)
     *  respeta lo que eligio el usuario en la pestana Gamer. */
    private void quitarHud(boolean guardarPref) {
        if (hud != null && wm != null) {
            try { wm.removeView(hud); } catch (Throwable ignored) { }
        }
        hud = null;
        hudActivo = false;
        hudFirmaActual = "";
        if (guardarPref) guardarHud(this, false);
        actualizarBtnHud();
    }

    /** Mantiene la mira sincronizada con la pestana Gamer (preferencia + estilo). */
    private void sincronizarHud() {
        if (wm == null) return;
        boolean pref = hudPreferido(this);
        if (pref && hud == null) {
            try { mostrarHud(); } catch (Throwable ignored) { }
        } else if (!pref && hud != null) {
            quitarHud(false);
        } else if (pref && hud != null && !firmaHud(this).equals(hudFirmaActual)) {
            quitarHud(false);
            try { mostrarHud(); } catch (Throwable ignored) { }
        }
    }

    private void actualizarBtnHud() {
        if (btnHud != null) {
            String[] nombres = {"Aro", "Punto", "Cruz", "Semi-cruz", "Chevron", "Aro+punto"};
            int est = hudEstilo(this);
            String nom = nombres[est < 0 ? 0 : Math.min(est, HUD_ESTILOS - 1)];
            btnHud.setText(hudActivo
                    ? ("🎯 Mira flotante (" + nom + "): ENCENDIDA (tocar para apagar)")
                    : ("🎯 Mira flotante (" + nom + "): apagada (tocar para encender)"));
        }
    }

    /** Mira flotante estilo Crosshair Studio MACRA: 6 formas, color, tamano y opacidad. */
    private static class CrosshairView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final int estilo;
        private final float esc;

        CrosshairView(Context c, int estilo, int color, int tam, int opac) {
            super(c);
            this.estilo = estilo;
            this.esc = Math.max(0.6f, Math.min(1.6f, tam / 100f));
            float dens = getResources().getDisplayMetrics().density;
            int alfa = Math.round(255f * Math.max(0.3f, Math.min(1f, opac / 100f)));
            p.setColor((color & 0x00FFFFFF) | (alfa << 24));
            p.setStrokeWidth(Math.max(1.6f, dens * 1.7f * Math.min(1.25f, esc)));
            p.setStrokeCap(Paint.Cap.ROUND);
            p.setStrokeJoin(Paint.Join.ROUND);
            p.setStyle(estilo == 1 ? Paint.Style.FILL : Paint.Style.STROKE);
        }

        @Override
        protected void onDraw(Canvas cv) {
            float w = getWidth(), hgt = getHeight();
            float cx = w / 2f, cy = hgt / 2f;
            float m = Math.min(w, hgt);
            float R = Math.min(m * 0.44f, m * 0.36f * esc + m * 0.06f);
            switch (estilo) {
                case 1:
                    cv.drawCircle(cx, cy, Math.max(2.2f, m * 0.085f * esc), p);
                    return;
                case 2: {
                    float gap = R * 0.18f;
                    cv.drawLine(cx - R, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + R, cy, p);
                    cv.drawLine(cx, cy - R, cx, cy - gap, p);
                    cv.drawLine(cx, cy + gap, cx, cy + R, p);
                    return;
                }
                case 3: {
                    float gap = R * 0.2f;
                    cv.drawLine(cx - R, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + R, cy, p);
                    cv.drawLine(cx, cy - gap, cx, cy - R, p);
                    return;
                }
                case 4: {
                    float R2 = R * 0.78f;
                    cv.drawLine(cx - R2, cy + R2 * 0.45f, cx, cy - R2 * 0.45f, p);
                    cv.drawLine(cx, cy - R2 * 0.45f, cx + R2, cy + R2 * 0.45f, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy + R2 * 0.02f, Math.max(1.6f, m * 0.045f * esc), p);
                    p.setStyle(antes);
                    return;
                }
                case 5: {
                    float r = R * 0.72f;
                    cv.drawCircle(cx, cy, r, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy, Math.max(1.8f, r * 0.16f), p);
                    p.setStyle(antes);
                    return;
                }
                default: {
                    float r = R * 0.62f;
                    float gap = r * 0.32f;
                    cv.drawCircle(cx, cy, r, p);
                    cv.drawLine(cx - r * 1.28f, cy, cx - gap, cy, p);
                    cv.drawLine(cx + gap, cy, cx + r * 1.28f, cy, p);
                    cv.drawLine(cx, cy - r * 1.28f, cx, cy - gap, p);
                    cv.drawLine(cx, cy + gap, cx, cy + r * 1.28f, p);
                    Paint.Style antes = p.getStyle();
                    p.setStyle(Paint.Style.FILL);
                    cv.drawCircle(cx, cy, Math.max(1.5f, r * 0.13f), p);
                    p.setStyle(antes);
                }
            }
        }
    }

    // ------------------------------------------------------------------ panel lateral

    private GradientDrawable fondo(int colorArriba, int colorAbajo, int stroke, float radioDp) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{colorArriba, colorAbajo});
        g.setCornerRadius(dp(radioDp));
        if (stroke != 0) g.setStroke(dp(1), stroke);
        return g;
    }

    private TextView texto(String s, float sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private TextView boton(String s, int colorA, int colorB, int colorTexto, int stroke, View.OnClickListener click) {
        TextView b = texto(s, 13, colorTexto, true);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(10), dp(11), dp(10), dp(11));
        b.setBackground(fondo(colorA, colorB, stroke, 14));
        b.setClickable(true);
        b.setFocusable(true);
        b.setOnClickListener(click);
        return b;
    }

    private LinearLayout.LayoutParams ancho(int topDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(topDp), 0, 0);
        return lp;
    }

    private void mostrarPanel() {
        if (panel != null) quitarPanel();
        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);
        caja.setPadding(dp(14), dp(12), dp(14), dp(13));
        caja.setBackground(fondo(0xF212235A, 0xF2060E2A, 0xCC2FD8FF, 22));
        caja.setElevation(dp(12));

        LinearLayout cab = new LinearLayout(this);
        cab.setOrientation(LinearLayout.HORIZONTAL);
        cab.setGravity(Gravity.CENTER_VERTICAL);
        TextView titulo = texto("⚡ MACRA PANEL", 15, 0xFFFFFFFF, true);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        cab.addView(titulo, tlp);
        cab.addView(texto("GAME ASSISTANT", 9, 0xFF7FE9FF, true));
        caja.addView(cab, ancho(0));

        TextView sub = texto("Pestaña pegada al borde derecho: arrástrala en vertical y tócala para abrir/cerrar · entrena y mira tu sensibilidad aquí mismo, sin salir del juego", 9.5f, 0xFF8FB4EA, false);
        caja.addView(sub, ancho(3));

        txtStats = texto("Leyendo estado del teléfono…", 13, 0xFFEAF4FF, true);
        txtStats.setLineSpacing(dp(2), 1f);
        caja.addView(txtStats, ancho(9));

        btnBoost = boton("⚡ HYPER BOOST", 0xFF2FD8FF, 0xFF2F6BFF, 0xFF04102E, 0, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                lanzarBoost();
            }
        });
        caja.addView(btnBoost, ancho(8));

        TextView btnPro = boton("🎚️ Ver mi sensibilidad (0–200%)", 0xFF122056, 0xFF0B1740, 0xFFFFFFFF, 0xFF23418F, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                mostrarSensi(null);
            }
        });
        caja.addView(btnPro, ancho(6));

        TextView btnEntreno = boton("🎯 Entrenar EN VIVO aquí mismo", 0xFF123D2E, 0xFF0B2A20, 0xFFB8FFD9, 0xFF1F8F63, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                iniciarEntreno();
            }
        });
        caja.addView(btnEntreno, ancho(6));

        btnHud = boton("", 0xFF122056, 0xFF0B1740, 0xFFFFFFFF, 0xFF23418F, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (hudActivo) quitarHud(true); else mostrarHud();
            }
        });
        actualizarBtnHud();
        caja.addView(btnHud, ancho(6));

        txtRes = texto("", 11.5f, 0xFF86EFAC, true);
        txtRes.setVisibility(View.GONE);
        caja.addView(txtRes, ancho(6));

        LinearLayout fila = new LinearLayout(this);
        fila.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams mitad1 = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        mitad1.setMargins(0, dp(6), dp(4), 0);
        TextView btnOcultar = boton("Ocultar", 0xFF1A2F6E, 0xFF122056, 0xFFCFE4FF, 0xFF23418F, new View.OnClickListener() {
            @Override
            public void onClick(View v) { quitarPanel(); }
        });
        fila.addView(btnOcultar, mitad1);
        LinearLayout.LayoutParams mitad2 = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        mitad2.setMargins(dp(4), dp(6), 0, 0);
        TextView btnApagar = boton("Apagar panel", 0xFF3A1230, 0xFF2A0C24, 0xFFFFB4C8, 0xFF7A2748, new View.OnClickListener() {
            @Override
            public void onClick(View v) { pararTodo(); }
        });
        fila.addView(btnApagar, mitad2);
        caja.addView(fila, ancho(0));

        panel = caja;
        int[] pant = pantalla();
        int anchoPanel = Math.min(dp(308), pant[0] - dp(46));
        lpPanel = new WindowManager.LayoutParams(
                anchoPanel, WindowManager.LayoutParams.WRAP_CONTENT,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lpPanel.gravity = Gravity.TOP | (ladoDerecha ? Gravity.END : Gravity.START);
        lpPanel.x = 0;
        int yPestana = lpPestana != null ? lpPestana.y : (int) (pant[1] * 0.36f);
        int y = yPestana - dp(70);
        lpPanel.y = Math.max(dp(44), Math.min(y, Math.max(dp(44), pant[1] - dp(430))));
        panel.setTranslationX(ladoDerecha ? anchoPanel : -anchoPanel);
        try {
            wm.addView(panel, lpPanel);
        } catch (Throwable t) {
            panel = null;
            Toast.makeText(this, "No se pudo abrir el panel: " + t.getMessage(), Toast.LENGTH_SHORT).show();
            return;
        }
        panelAbierto = true;
        panel.animate().translationX(0f).setDuration(200).setInterpolator(new DecelerateInterpolator()).start();
        actualizarStats();
    }

    /** Crea o reutiliza la MISMA ventana flotante del panel y mete dentro el entrenamiento o
     *  la sensibilidad. La ventana nunca se vuelve pantalla completa ni abre la app: el juego
     *  sigue debajo y no se pausa. */
    private void mostrarVentanaContenido(View contenido) {
        if (wm == null) return;
        boolean nueva = panel == null;
        if (nueva) {
            LinearLayout caja = new LinearLayout(this);
            caja.setOrientation(LinearLayout.VERTICAL);
            caja.setElevation(dp(12));
            caja.setBackground(fondo(0xF212235A, 0xF2060E2A, 0xCC2FD8FF, 22));
            panel = caja;
        }
        panel.removeAllViews();
        panel.setPadding(dp(8), dp(8), dp(8), dp(8));
        panel.setTranslationX(0f);
        txtStats = null;
        txtRes = null;
        btnBoost = null;
        btnHud = null;
        panel.addView(contenido, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.MATCH_PARENT));
        int[] pant = pantalla();
        int ancho = Math.min(dp(360), Math.max(dp(220), pant[0] - dp(36)));
        int alto = Math.min(dp(540), Math.max(dp(340), pant[1] - dp(72)));
        if (lpPanel == null) lpPanel = new WindowManager.LayoutParams();
        lpPanel.width = ancho;
        lpPanel.height = alto;
        lpPanel.type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        lpPanel.flags = WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE;
        lpPanel.format = PixelFormat.TRANSLUCENT;
        lpPanel.gravity = Gravity.TOP | (ladoDerecha ? Gravity.END : Gravity.START);
        lpPanel.x = 0;
        lpPanel.y = Math.max(dp(28), (pant[1] - alto) / 2);
        try {
            if (nueva) wm.addView(panel, lpPanel);
            else wm.updateViewLayout(panel, lpPanel);
        } catch (Throwable t) {
            if (nueva) panel = null;
            Toast.makeText(this, "No se pudo abrir la ventana flotante: " + t.getMessage(), Toast.LENGTH_LONG).show();
            return;
        }
        panelAbierto = true;
    }

    private void iniciarEntreno() {
        if (entreno != null) return;
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            Toast.makeText(this, "Falta el permiso «Aparecer sobre otras apps» para entrenar en la ventana flotante", Toast.LENGTH_LONG).show();
            return;
        }
        entreno = new EntrenoOverlay(this, new EntrenoOverlay.Listener() {
            @Override
            public void alCerrarEntreno(final String resumen, final boolean guardada) {
                if (h == null) return;
                // Se difiere al siguiente ciclo para no quitar la vista en medio de su propio toque.
                h.post(new Runnable() {
                    @Override
                    public void run() {
                        entreno = null;
                        if (!vivo) return;
                        if (guardada) {
                            try {
                                Toast.makeText(PanelService.this, "✅ Perfil guardado · " + resumen, Toast.LENGTH_LONG).show();
                            } catch (Throwable ignored) { }
                            mostrarSensi(null);
                        } else {
                            mostrarPanel();
                        }
                    }
                });
            }
        });
        try {
            View v = entreno.crearVista();
            mostrarVentanaContenido(v);
        } catch (Throwable t) {
            entreno = null;
            Toast.makeText(this, "No se pudo iniciar el entrenamiento en la ventana: " + t.getMessage(), Toast.LENGTH_LONG).show();
            mostrarPanel();
        }
    }

    /** Muestra la sensibilidad perfecta (0-200%, sin Franco ni Mira libre/camara) en la
     *  ventana flotante, sin abrir la app ni salir del juego. */
    private void mostrarSensi(String juegoInicial) {
        if (wm == null) return;
        String juego = juegoInicial != null ? juegoInicial : juegoSensi;
        if (juego == null) {
            try {
                JSONObject cfg = new JSONObject(getSharedPreferences("macra_pro", MODE_PRIVATE).getString("cfg", "{}"));
                juego = cfg.optString("juego", "freefire");
            } catch (Throwable t) {
                juego = "freefire";
            }
        }
        boolean valido = false;
        for (String k : SensiCalc.ORDEN) {
            if (k.equals(juego)) { valido = true; break; }
        }
        if (!valido) juego = "freefire";
        juegoSensi = juego;
        SensiVista sv = new SensiVista(this, juego, new SensiVista.Listener() {
            @Override
            public void alElegirJuego(String clave) {
                juegoSensi = clave;
                guardarJuegoCfg(clave);
            }

            @Override
            public void alVolver() {
                mostrarPanel();
            }

            @Override
            public void alOcultar() {
                quitarPanel();
            }
        });
        try {
            if (entreno != null) {
                entreno.cerrarSilencioso();
                entreno = null;
            }
            mostrarVentanaContenido(sv);
        } catch (Throwable t) {
            Toast.makeText(this, "No se pudo mostrar la sensibilidad en la ventana: " + t.getMessage(), Toast.LENGTH_LONG).show();
            mostrarPanel();
        }
    }

    /** Guarda el juego elegido en la misma config que usa la pestana Pro (macra_pro.cfg). */
    private void guardarJuegoCfg(String clave) {
        try {
            SharedPreferences sp = getSharedPreferences("macra_pro", MODE_PRIVATE);
            JSONObject c;
            try { c = new JSONObject(sp.getString("cfg", "{}")); } catch (Throwable t) { c = new JSONObject(); }
            c.put("juego", clave);
            sp.edit().putString("cfg", c.toString()).apply();
        } catch (Throwable ignored) { }
    }

    private void lanzarBoost() {
        if (btnBoost == null) return;
        btnBoost.setEnabled(false);
        btnBoost.setText("⏳ OPTIMIZANDO…");
        new Thread(new Runnable() {
            @Override
            public void run() {
                final JSONObject r = BoostUtil.boost(getApplicationContext());
                if (h == null) return;
                h.post(new Runnable() {
                    @Override
                    public void run() {
                        boolean ok = !r.has("error");
                        String msg;
                        if (ok) {
                            msg = "✅ " + r.optInt("liberadoMb", 0) + " MB libres · RAM "
                                    + r.optInt("ramAntesPct", 0) + "% → " + r.optInt("ramDespuesPct", 0) + "%"
                                    + " · " + r.optInt("appsCerradas", 0) + " apps en 2º plano"
                                    + " · RAM Plus " + r.optInt("swapAntesMb", 0) + "→" + r.optInt("swapDespuesMb", 0) + " MB"
                                    + (r.optBoolean("animacionesOk", false) ? " · animaciones en 0" : "");
                        } else {
                            msg = "No se pudo: " + r.optString("error");
                        }
                        if (txtRes != null) {
                            txtRes.setVisibility(View.VISIBLE);
                            txtRes.setText(msg);
                        }
                        try { Toast.makeText(PanelService.this, msg, Toast.LENGTH_SHORT).show(); } catch (Throwable ignored) { }
                        if (btnBoost != null) {
                            btnBoost.setEnabled(true);
                            btnBoost.setText("⚡ HYPER BOOST");
                        }
                        actualizarStats();
                    }
                });
            }
        }, "macra-panel-boost").start();
    }

    private void abrirPro() {
        try {
            Intent i = new Intent(this, MainActivity.class);
            i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            i.putExtra("abrir_tab", "pro");
            startActivity(i);
            quitarPanel();
        } catch (Throwable ignored) { }
    }

    private String estadoStats() {
        String s;
        try {
            JSONObject e = BoostUtil.estado(this);
            int ramPct = e.optInt("ramPct", 0);
            int libreMb = e.optInt("ramLibreMb", 0);
            int totalMb = e.optInt("ramTotalMb", 0);
            JSONObject bat = e.optJSONObject("bateria");
            String b = "—";
            if (bat != null) {
                int p = bat.optInt("pct", -1);
                double t = bat.optDouble("tempC", -1);
                b = (p >= 0 ? p + "%" : "—") + (bat.optBoolean("cargando", false) ? " ⚡" : "");
                if (t > 0) b += " · " + t + " °C";
            }
            JSONObject alm = e.optJSONObject("almacenamiento");
            String al = alm != null ? ("Almacenamiento " + alm.optInt("pct", 0) + "% · " + alm.optDouble("libreGb", 0) + " GB libres\n") : "";
            long swap = e.optLong("swapUsadoMb", 0);
            double hz = e.optDouble("refrescoHz", 0);
            boolean ahorro = e.optBoolean("ahorroBateria", false);
            s = "RAM " + ramPct + "% · " + libreMb + " de " + totalMb + " MB libres"
                    + (swap > 0 ? " · RAM Plus " + swap + " MB" : "") + "\n"
                    + (hz > 0 ? "Pantalla " + (Math.round(hz) == hz ? String.valueOf(Math.round(hz)) : String.valueOf(hz)) + " Hz · " : "")
                    + "Batería " + b + "\n"
                    + (ahorro ? "Ahorro de batería: ACTIVADO (baja rendimiento)\n" : "")
                    + al + "Toca la pestaña ⚡ del borde derecho para abrir/cerrar";
        } catch (Throwable t) {
            s = "No se pudo leer RAM/batería";
        }
        return s;
    }

    private void actualizarStats() {
        if (txtStats == null) return;
        txtStats.setText(estadoStats());
    }

    private void iniciarTick() {
        if (tick == null) {
            tick = new Runnable() {
                @Override
                public void run() {
                    if (!vivo) return;
                    actualizarStats();
                    sincronizarHud();
                    if (h != null) h.postDelayed(this, 1000);
                }
            };
        }
        if (h != null) {
            h.removeCallbacks(tick);
            h.postDelayed(tick, 1000);
        }
    }

    // ------------------------------------------------------------------ notificacion

    private Notification construirNotificacion() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26 && nm != null) {
            try {
                NotificationChannel ch = new NotificationChannel(CANAL, "MACRA Panel de juego",
                        NotificationManager.IMPORTANCE_LOW);
                ch.setDescription("Pestaña lateral flotante para boostear y ver el estado del cel sobre tus juegos.");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            } catch (Throwable ignored) { }
        }
        Intent abrir = new Intent(this, MainActivity.class);
        abrir.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent piAbrir = PendingIntent.getActivity(this, 3, abrir,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent parar = new Intent(this, PanelService.class);
        parar.setAction(ACCION_PARAR);
        PendingIntent piParar = PendingIntent.getService(this, 4, parar,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            b = new Notification.Builder(this, CANAL);
        } else {
            b = new Notification.Builder(this);
        }
        b.setContentTitle("MACRA Panel de juego activo")
                .setContentText("Toca la pestaña ⚡ del borde de la pantalla para boostear o abrir el entrenamiento Pro")
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_menu_close_clear_cancel, "Apagar panel", piParar).build());
        return b.build();
    }
}
