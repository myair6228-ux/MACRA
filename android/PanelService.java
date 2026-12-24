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
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.PixelFormat;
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
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

/**
 * MACRA Panel de juego flotante (estilo Game Assistant de OPPO Reno / Game Space).
 *
 * - Burbuja flotante "⚡" que se puede arrastrar sobre cualquier juego (requiere permiso de
 *   "Aparecer sobre otras apps" / SYSTEM_ALERT_WINDOW, que el usuario concede a mano).
 * - Al tocarla abre un panel compacto con: RAM/bateria/temperatura en vivo, BOOST inmediato
 *   (misma logica que el booster de la app), acceso al entrenamiento Pro (sensibilidad y
 *   boton de disparo), punto de mira opcional (HUD no tocable) y cerrar el panel.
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

    private WindowManager wm;
    private Handler h;
    private View burbuja;
    private LinearLayout panel;
    private View hud;
    private WindowManager.LayoutParams lpBurbuja;
    private WindowManager.LayoutParams lpPanel;
    private boolean panelAbierto = false;
    private boolean hudActivo = false;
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

    private int dp(float v) {
        return (int) (v * getResources().getDisplayMetrics().density + 0.5f);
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
        if (burbuja == null) {
            try {
                crearBurbuja();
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
        quitarHud();
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        try {
            if (burbuja != null && wm != null) wm.removeView(burbuja);
        } catch (Throwable ignored) { }
        burbuja = null;
        marcarActivo(this, false);
        try { stopForeground(true); } catch (Throwable ignored) { }
        stopSelf();
    }

    @Override
    public void onDestroy() {
        vivo = false;
        quitarPanel();
        quitarHud();
        try {
            if (burbuja != null && wm != null) wm.removeView(burbuja);
        } catch (Throwable ignored) { }
        burbuja = null;
        marcarActivo(this, false);
        if (h != null && tick != null) {
            try { h.removeCallbacks(tick); } catch (Throwable ignored) { }
        }
        super.onDestroy();
    }

    // ------------------------------------------------------------------ burbuja

    private void crearBurbuja() {
        DisplayMetrics dm = getResources().getDisplayMetrics();
        int tam = dp(54);
        TextView b = new TextView(this);
        b.setText("⚡");
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
        b.setTextColor(Color.WHITE);
        b.setGravity(Gravity.CENTER);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setElevation(dp(8));
        GradientDrawable fondo = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{0xFF2FD8FF, 0xFF2F6BFF, 0xFF6D5BFF});
        fondo.setShape(GradientDrawable.OVAL);
        fondo.setStroke(dp(2), 0xCCFFFFFF);
        b.setBackground(fondo);

        lpBurbuja = new WindowManager.LayoutParams(
                tam, tam,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lpBurbuja.gravity = Gravity.TOP | Gravity.START;
        lpBurbuja.x = dp(6);
        lpBurbuja.y = (int) (dm.heightPixels * 0.30f);

        b.setOnTouchListener(new View.OnTouchListener() {
            private float downX, downY;
            private int iniX, iniY;
            private boolean movio;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        downX = e.getRawX();
                        downY = e.getRawY();
                        iniX = lpBurbuja.x;
                        iniY = lpBurbuja.y;
                        movio = false;
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        float dx = e.getRawX() - downX;
                        float dy = e.getRawY() - downY;
                        if (Math.abs(dx) > dp(6) || Math.abs(dy) > dp(6)) movio = true;
                        if (movio) {
                            DisplayMetrics m = getResources().getDisplayMetrics();
                            int maxX = Math.max(0, m.widthPixels - dp(58));
                            int maxY = Math.max(0, m.heightPixels - dp(70));
                            lpBurbuja.x = Math.max(0, Math.min(maxX, iniX + (int) dx));
                            lpBurbuja.y = Math.max(0, Math.min(maxY, iniY + (int) dy));
                            try { wm.updateViewLayout(v, lpBurbuja); } catch (Throwable ignored) { }
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        if (!movio) alternarPanel();
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        return true;
                }
                return false;
            }
        });

        wm.addView(b, lpBurbuja);
        burbuja = b;
    }

    private void alternarPanel() {
        if (panelAbierto) quitarPanel();
        else mostrarPanel();
    }

    private void quitarPanel() {
        if (panel != null && wm != null) {
            try { wm.removeView(panel); } catch (Throwable ignored) { }
        }
        panel = null;
        txtStats = null;
        txtRes = null;
        btnBoost = null;
        btnHud = null;
        panelAbierto = false;
    }

    // ------------------------------------------------------------------ HUD (punto de mira)

    private void mostrarHud() {
        if (hud != null || wm == null) return;
        CrosshairView c = new CrosshairView(this);
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                dp(34), dp(34),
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

    private void quitarHud() {
        if (hud != null && wm != null) {
            try { wm.removeView(hud); } catch (Throwable ignored) { }
        }
        hud = null;
        hudActivo = false;
        guardarHud(this, false);
        actualizarBtnHud();
    }

    private void actualizarBtnHud() {
        if (btnHud != null) {
            btnHud.setText(hudActivo ? "🎯 Punto de mira: ENCENDIDO (tocar para apagar)" : "🎯 Punto de mira: apagado (tocar para encender)");
        }
    }

    private static class CrosshairView extends View {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

        CrosshairView(Context c) {
            super(c);
            p.setColor(0xE62FD8FF);
            p.setStrokeWidth(Math.max(2f, getResources().getDisplayMetrics().density * 1.8f));
            p.setStyle(Paint.Style.STROKE);
        }

        @Override
        protected void onDraw(Canvas cv) {
            float w = getWidth(), hgt = getHeight();
            float cx = w / 2f, cy = hgt / 2f;
            float r = Math.min(w, hgt) * 0.28f;
            cv.drawCircle(cx, cy, r, p);
            cv.drawLine(cx - r * 1.45f, cy, cx - r * 0.35f, cy, p);
            cv.drawLine(cx + r * 0.35f, cy, cx + r * 1.45f, cy, p);
            cv.drawLine(cx, cy - r * 1.45f, cx, cy - r * 0.35f, p);
            cv.drawLine(cx, cy + r * 0.35f, cx, cy + r * 1.45f, p);
            cv.drawCircle(cx, cy, Math.max(1.5f, r * 0.09f), p);
        }
    }

    // ------------------------------------------------------------------ panel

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

        TextView sub = texto("Arrastra el ⚡ y tócalo para abrir/cerrar · no lee toques del juego", 9.5f, 0xFF8FB4EA, false);
        caja.addView(sub, ancho(3));

        txtStats = texto("Leyendo estado del teléfono…", 13, 0xFFEAF4FF, true);
        txtStats.setLineSpacing(dp(2), 1f);
        caja.addView(txtStats, ancho(9));

        btnBoost = boton("⚡ BOOST AHORA", 0xFF2FD8FF, 0xFF2F6BFF, 0xFF04102E, 0, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                lanzarBoost();
            }
        });
        caja.addView(btnBoost, ancho(8));

        TextView btnPro = boton("🎯 Sensibilidad y botón de disparo", 0xFF122056, 0xFF0B1740, 0xFFFFFFFF, 0xFF23418F, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                abrirPro();
            }
        });
        caja.addView(btnPro, ancho(6));

        btnHud = boton("", 0xFF122056, 0xFF0B1740, 0xFFFFFFFF, 0xFF23418F, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                if (hudActivo) quitarHud(); else mostrarHud();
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
        DisplayMetrics dm = getResources().getDisplayMetrics();
        lpPanel = new WindowManager.LayoutParams(
                Math.min(dp(300), dm.widthPixels - dp(20)), WindowManager.LayoutParams.WRAP_CONTENT,
                Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT);
        lpPanel.gravity = Gravity.TOP | Gravity.START;
        lpPanel.x = dp(6);
        int y = (burbuja != null && lpBurbuja != null) ? lpBurbuja.y - dp(70) : (int) (dm.heightPixels * 0.18f);
        lpPanel.y = Math.max(dp(40), Math.min(y, Math.max(dp(40), dm.heightPixels - dp(460))));
        try {
            wm.addView(panel, lpPanel);
        } catch (Throwable t) {
            panel = null;
            Toast.makeText(this, "No se pudo abrir el panel: " + t.getMessage(), Toast.LENGTH_SHORT).show();
            return;
        }
        panelAbierto = true;
        actualizarStats();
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
                            msg = "✅ Liberado " + r.optInt("liberadoMb", 0) + " MB · RAM "
                                    + r.optInt("ramAntesPct", 0) + "% → " + r.optInt("ramDespuesPct", 0) + "%"
                                    + " · " + r.optInt("appsCerradas", 0) + " apps";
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
                            btnBoost.setText("⚡ BOOST AHORA");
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
            s = "RAM " + ramPct + "% · " + libreMb + " de " + totalMb + " MB libres\n"
                    + "Batería " + b + "\n" + al + "Toca el ⚡ para este panel";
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
                ch.setDescription("Burbuja flotante para boostear y ver el estado del cel sobre tus juegos.");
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
                .setContentText("Toca el ⚡ flotante sobre tu juego para boostear o abrir el entrenamiento Pro")
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(piAbrir)
                .addAction(new Notification.Action.Builder(
                        android.R.drawable.ic_menu_close_clear_cancel, "Apagar panel", piParar).build());
        return b.build();
    }
}
